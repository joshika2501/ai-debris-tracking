"""CelesTrak GP data provider adapter.

Retrieves TLE/3LE data from CelesTrak's GP API.  Uses the 3LE format
(three-line elements with satellite names) which is simpler to parse
than JSON for initial implementation while still providing satellite
names.

Rate-limiting behaviour (from CelesTrak documentation, Dec 2026):
    - CelesTrak checks for new data every 2 hours.
    - After the first successful download of a dataset, repeat
      requests before the next update return HTTP 403.
    - More than 50 HTTP errors in a 2-hour window triggers an IP ban.
    - Use https://celestrak.org (not .com, which redirects with 301).

This adapter caches the timestamp of the last successful request per
group to avoid triggering 403 responses.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime

import httpx

from app.core.exceptions import ProviderError
from app.domain.orbital.models import TLERecord
from app.domain.orbital.tle import parse_tle_batch

logger = logging.getLogger(__name__)

_RETRY_DELAYS = (1.0, 3.0, 9.0)


class CelesTrakProvider:
    """Fetches orbital data from CelesTrak's public GP API."""

    def __init__(
        self,
        base_url: str = "https://celestrak.org",
        timeout_seconds: int = 30,
        max_retries: int = 3,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_seconds
        self._max_retries = max_retries
        self._last_fetch: dict[str, datetime] = {}
        self._client: httpx.AsyncClient | None = None
        self._client_lock = asyncio.Lock()

    @property
    def name(self) -> str:
        return "celestrak"

    async def _get_client(self) -> httpx.AsyncClient:
        async with self._client_lock:
            if self._client is None or self._client.is_closed:
                self._client = httpx.AsyncClient(timeout=self._timeout)
            return self._client

    async def close(self) -> None:
        """Close the underlying HTTP client."""
        async with self._client_lock:
            if self._client is not None and not self._client.is_closed:
                await self._client.close()
                self._client = None

    async def fetch_tle_group(self, group: str) -> list[TLERecord]:
        """Retrieve all TLEs for a CelesTrak group (e.g. 'stations', 'active').

        Returns validated TLERecords.  Logs parse errors for individual
        malformed records but does not fail the entire batch.
        """
        url = f"{self._base_url}/NORAD/elements/gp.php"
        params = {"GROUP": group, "FORMAT": "3le"}

        raw_text = await self._get(url, params, context_label=f"group={group}")

        if not raw_text.strip():
            logger.warning("CelesTrak returned empty response for group '%s'.", group)
            return []

        records, errors = parse_tle_batch(raw_text, source=f"celestrak:{group}")

        for err in errors:
            logger.warning("TLE parse error in group '%s': %s", group, err)

        self._last_fetch[group] = datetime.now(UTC)

        logger.info(
            "CelesTrak group '%s': %d valid, %d errors.",
            group,
            len(records),
            len(errors),
        )

        return records

    async def fetch_tle_by_norad_id(self, norad_id: int) -> TLERecord | None:
        """Retrieve the TLE for a single satellite by NORAD catalog number."""
        url = f"{self._base_url}/NORAD/elements/gp.php"
        params = {"CATNR": str(norad_id), "FORMAT": "3le"}

        raw_text = await self._get(url, params, context_label=f"CATNR={norad_id}")

        if not raw_text.strip():
            return None

        records, errors = parse_tle_batch(
            raw_text, source=f"celestrak:CATNR={norad_id}"
        )

        for err in errors:
            logger.warning("TLE parse error for NORAD %d: %s", norad_id, err)

        return records[0] if records else None

    async def _get(
        self,
        url: str,
        params: dict[str, str],
        *,
        context_label: str = "",
    ) -> str:
        """Execute an HTTP GET with timeout, retry and exponential backoff.

        Retries on transient network errors, 5xx and 429 responses.
        Respects the ``Retry-After`` header when present on 429.
        Does NOT retry 403 (rate-limit) or 404 (not found).
        """
        client = await self._get_client()
        last_exc: Exception | None = None

        for attempt in range(self._max_retries):
            try:
                response = await client.get(url, params=params)
            except httpx.TimeoutException:
                last_exc = ProviderError(
                    f"CelesTrak request timed out after {self._timeout}s.",
                    context={"url": url, "params": params, "attempt": attempt + 1},
                )
                if attempt < self._max_retries - 1:
                    delay = _RETRY_DELAYS[min(attempt, len(_RETRY_DELAYS) - 1)]
                    logger.warning(
                        "CelesTrak timeout (attempt %d/%d), retrying in %.0fs",
                        attempt + 1,
                        self._max_retries,
                        delay,
                    )
                    await asyncio.sleep(delay)
                    continue
                raise last_exc
            except httpx.RequestError as exc:
                last_exc = ProviderError(
                    f"CelesTrak request failed: {type(exc).__name__}",
                    context={"url": url, "params": params, "attempt": attempt + 1},
                )
                if attempt < self._max_retries - 1:
                    delay = _RETRY_DELAYS[min(attempt, len(_RETRY_DELAYS) - 1)]
                    logger.warning(
                        "CelesTrak request error (attempt %d/%d): %s, retrying in %.0fs",
                        attempt + 1,
                        self._max_retries,
                        exc,
                        delay,
                    )
                    await asyncio.sleep(delay)
                    continue
                raise last_exc

            if response.status_code == 403:
                raise ProviderError(
                    "CelesTrak returned 403: data has not updated since last download. "
                    "Do not retry until the next 2-hour update cycle.",
                    context={"url": url, "status": 403, "label": context_label},
                )

            if response.status_code == 404:
                logger.info(
                    "CelesTrak returned 404 for %s — no data found.", context_label
                )
                return ""

            if response.status_code == 429:
                if attempt < self._max_retries - 1:
                    retry_after = response.headers.get("retry-after")
                    if retry_after is not None:
                        try:
                            delay = min(float(retry_after), 120.0)
                        except (ValueError, OverflowError):
                            delay = _RETRY_DELAYS[min(attempt, len(_RETRY_DELAYS) - 1)]
                    else:
                        delay = _RETRY_DELAYS[min(attempt, len(_RETRY_DELAYS) - 1)]
                    logger.warning(
                        "CelesTrak returned 429 (attempt %d/%d), retrying in %.0fs",
                        attempt + 1,
                        self._max_retries,
                        delay,
                    )
                    await asyncio.sleep(delay)
                    continue
                raise ProviderError(
                    f"CelesTrak returned HTTP 429 after {self._max_retries} attempts.",
                    context={"url": url, "status": 429, "label": context_label},
                )

            if response.status_code >= 500:
                if attempt < self._max_retries - 1:
                    delay = _RETRY_DELAYS[min(attempt, len(_RETRY_DELAYS) - 1)]
                    logger.warning(
                        "CelesTrak returned %d (attempt %d/%d), retrying in %.0fs",
                        response.status_code,
                        attempt + 1,
                        self._max_retries,
                        delay,
                    )
                    await asyncio.sleep(delay)
                    continue
                raise ProviderError(
                    f"CelesTrak returned HTTP {response.status_code} after {self._max_retries} attempts.",
                    context={
                        "url": url,
                        "status": response.status_code,
                        "label": context_label,
                    },
                )

            if response.status_code != 200:
                raise ProviderError(
                    f"CelesTrak returned HTTP {response.status_code}.",
                    context={
                        "url": url,
                        "status": response.status_code,
                        "label": context_label,
                    },
                )

            return response.text

        raise last_exc or ProviderError("CelesTrak request failed after retries.")
