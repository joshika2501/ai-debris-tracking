"""Tests for the CelesTrak provider adapter with mocked HTTP responses."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import httpx
import pytest

from app.core.exceptions import ProviderError
from app.infrastructure.providers.celestrak import CelesTrakProvider
from tests.fixtures.tle.sample_tles import (
    ISS_LINE1,
    ISS_LINE2,
    ISS_NAME,
    ISS_NORAD_ID,
    THREE_LINE_BLOCK,
)


def _mock_response(status_code: int = 200, text: str = "") -> httpx.Response:
    """Build a mock httpx Response."""
    return httpx.Response(
        status_code=status_code, text=text, request=httpx.Request("GET", "https://test")
    )


def _provider_with_mock(mock_client: AsyncMock, **kwargs: object) -> CelesTrakProvider:
    """Create a provider with a pre-injected mock client."""
    provider = CelesTrakProvider(**kwargs)
    provider._client = mock_client
    return provider


class TestCelesTrakProvider:
    """CelesTrak adapter with mocked HTTP client."""

    @pytest.mark.anyio
    async def test_fetch_group_returns_records(self) -> None:
        mock_client = AsyncMock()
        mock_client.is_closed = False
        mock_client.get = AsyncMock(return_value=_mock_response(200, THREE_LINE_BLOCK))
        provider = _provider_with_mock(mock_client)

        records = await provider.fetch_tle_group("stations")

        assert len(records) == 2
        assert records[0].norad_id == ISS_NORAD_ID
        assert records[0].name == ISS_NAME

    @pytest.mark.anyio
    async def test_fetch_group_empty_response(self) -> None:
        mock_client = AsyncMock()
        mock_client.is_closed = False
        mock_client.get = AsyncMock(return_value=_mock_response(200, ""))
        provider = _provider_with_mock(mock_client)

        records = await provider.fetch_tle_group("empty")
        assert len(records) == 0

    @pytest.mark.anyio
    async def test_fetch_raises_on_403(self) -> None:
        mock_client = AsyncMock()
        mock_client.is_closed = False
        mock_client.get = AsyncMock(return_value=_mock_response(403, "Rate limited"))
        provider = _provider_with_mock(mock_client)

        with pytest.raises(ProviderError, match="403"):
            await provider.fetch_tle_group("stations")

    @pytest.mark.anyio
    async def test_fetch_raises_on_server_error(self) -> None:
        mock_client = AsyncMock()
        mock_client.is_closed = False
        mock_client.get = AsyncMock(return_value=_mock_response(500, "Internal Error"))
        provider = _provider_with_mock(mock_client, max_retries=1)

        with pytest.raises(ProviderError, match="500"):
            await provider.fetch_tle_group("stations")

    @pytest.mark.anyio
    async def test_fetch_404_returns_empty(self) -> None:
        mock_client = AsyncMock()
        mock_client.is_closed = False
        mock_client.get = AsyncMock(return_value=_mock_response(404, ""))
        provider = _provider_with_mock(mock_client)

        records = await provider.fetch_tle_group("nonexistent")
        assert len(records) == 0

    @pytest.mark.anyio
    async def test_fetch_raises_on_timeout(self) -> None:
        mock_client = AsyncMock()
        mock_client.is_closed = False
        mock_client.get = AsyncMock(side_effect=httpx.TimeoutException("timed out"))
        provider = _provider_with_mock(mock_client, timeout_seconds=1, max_retries=1)

        with pytest.raises(ProviderError, match="timed out"):
            await provider.fetch_tle_group("stations")

    @pytest.mark.anyio
    async def test_fetch_raises_on_connection_error(self) -> None:
        mock_client = AsyncMock()
        mock_client.is_closed = False
        mock_client.get = AsyncMock(side_effect=httpx.ConnectError("DNS failed"))
        provider = _provider_with_mock(mock_client, max_retries=1)

        with pytest.raises(ProviderError):
            await provider.fetch_tle_group("stations")

    @pytest.mark.anyio
    async def test_fetch_by_norad_id(self) -> None:
        single_tle = f"{ISS_NAME}\n{ISS_LINE1}\n{ISS_LINE2}\n"
        mock_client = AsyncMock()
        mock_client.is_closed = False
        mock_client.get = AsyncMock(return_value=_mock_response(200, single_tle))
        provider = _provider_with_mock(mock_client)

        record = await provider.fetch_tle_by_norad_id(ISS_NORAD_ID)

        assert record is not None
        assert record.norad_id == ISS_NORAD_ID

    @pytest.mark.anyio
    async def test_fetch_by_norad_id_not_found(self) -> None:
        mock_client = AsyncMock()
        mock_client.is_closed = False
        mock_client.get = AsyncMock(return_value=_mock_response(200, ""))
        provider = _provider_with_mock(mock_client)

        record = await provider.fetch_tle_by_norad_id(99999)
        assert record is None

    def test_provider_name(self) -> None:
        provider = CelesTrakProvider()
        assert provider.name == "celestrak"

    @pytest.mark.anyio
    async def test_malformed_tle_in_response_logged_not_fatal(self) -> None:
        broken = f"{ISS_NAME}\n{ISS_LINE1}\nBROKEN LINE THAT IS NOT A VALID TLE LINE 2 AT ALL MISSING STUFF HERE\n"
        mock_client = AsyncMock()
        mock_client.is_closed = False
        mock_client.get = AsyncMock(return_value=_mock_response(200, broken))
        provider = _provider_with_mock(mock_client)

        records = await provider.fetch_tle_group("stations")
        assert len(records) == 0


class TestCelesTrakRetry:
    """Retry with exponential backoff for transient failures."""

    @pytest.mark.anyio
    async def test_retries_on_timeout_then_succeeds(self) -> None:
        mock_client = AsyncMock()
        mock_client.is_closed = False
        mock_client.get = AsyncMock(
            side_effect=[
                httpx.TimeoutException("timeout"),
                _mock_response(200, THREE_LINE_BLOCK),
            ]
        )
        provider = _provider_with_mock(mock_client, max_retries=2)

        with patch(
            "app.infrastructure.providers.celestrak.asyncio.sleep",
            new_callable=AsyncMock,
        ):
            records = await provider.fetch_tle_group("stations")

        assert len(records) == 2
        assert mock_client.get.call_count == 2

    @pytest.mark.anyio
    async def test_retries_on_500_then_succeeds(self) -> None:
        mock_client = AsyncMock()
        mock_client.is_closed = False
        mock_client.get = AsyncMock(
            side_effect=[
                _mock_response(500, "error"),
                _mock_response(200, THREE_LINE_BLOCK),
            ]
        )
        provider = _provider_with_mock(mock_client, max_retries=2)

        with patch(
            "app.infrastructure.providers.celestrak.asyncio.sleep",
            new_callable=AsyncMock,
        ):
            records = await provider.fetch_tle_group("stations")

        assert len(records) == 2

    @pytest.mark.anyio
    async def test_does_not_retry_403(self) -> None:
        mock_client = AsyncMock()
        mock_client.is_closed = False
        mock_client.get = AsyncMock(return_value=_mock_response(403, "Rate limited"))
        provider = _provider_with_mock(mock_client, max_retries=3)

        with pytest.raises(ProviderError, match="403"):
            await provider.fetch_tle_group("stations")

        assert mock_client.get.call_count == 1

    @pytest.mark.anyio
    async def test_exhausts_retries_on_persistent_timeout(self) -> None:
        mock_client = AsyncMock()
        mock_client.is_closed = False
        mock_client.get = AsyncMock(side_effect=httpx.TimeoutException("timeout"))
        provider = _provider_with_mock(mock_client, max_retries=3)

        with (
            patch(
                "app.infrastructure.providers.celestrak.asyncio.sleep",
                new_callable=AsyncMock,
            ),
            pytest.raises(ProviderError, match="timed out"),
        ):
            await provider.fetch_tle_group("stations")

        assert mock_client.get.call_count == 3

    @pytest.mark.anyio
    async def test_close_shuts_down_client(self) -> None:
        mock_client = AsyncMock()
        mock_client.is_closed = False
        mock_client.close = AsyncMock()
        provider = _provider_with_mock(mock_client)

        await provider.close()

        mock_client.close.assert_called_once()


class TestCelesTrak429:
    """HTTP 429 handling with Retry-After header."""

    @pytest.mark.anyio
    async def test_retries_on_429_with_retry_after(self) -> None:
        mock_client = AsyncMock()
        mock_client.is_closed = False
        response_429 = httpx.Response(
            status_code=429,
            text="Rate limited",
            headers={"retry-after": "5"},
            request=httpx.Request("GET", "https://test"),
        )
        mock_client.get = AsyncMock(
            side_effect=[response_429, _mock_response(200, THREE_LINE_BLOCK)]
        )
        provider = _provider_with_mock(mock_client, max_retries=2)

        with patch(
            "app.infrastructure.providers.celestrak.asyncio.sleep",
            new_callable=AsyncMock,
        ) as mock_sleep:
            records = await provider.fetch_tle_group("stations")

        assert len(records) == 2
        mock_sleep.assert_called_once_with(5.0)

    @pytest.mark.anyio
    async def test_429_without_retry_after_uses_backoff(self) -> None:
        mock_client = AsyncMock()
        mock_client.is_closed = False
        mock_client.get = AsyncMock(
            side_effect=[_mock_response(429, ""), _mock_response(200, THREE_LINE_BLOCK)]
        )
        provider = _provider_with_mock(mock_client, max_retries=2)

        with patch(
            "app.infrastructure.providers.celestrak.asyncio.sleep",
            new_callable=AsyncMock,
        ) as mock_sleep:
            records = await provider.fetch_tle_group("stations")

        assert len(records) == 2
        mock_sleep.assert_called_once_with(1.0)

    @pytest.mark.anyio
    async def test_429_retry_after_capped_at_120(self) -> None:
        mock_client = AsyncMock()
        mock_client.is_closed = False
        response_429 = httpx.Response(
            status_code=429,
            text="",
            headers={"retry-after": "9999"},
            request=httpx.Request("GET", "https://test"),
        )
        mock_client.get = AsyncMock(
            side_effect=[response_429, _mock_response(200, THREE_LINE_BLOCK)]
        )
        provider = _provider_with_mock(mock_client, max_retries=2)

        with patch(
            "app.infrastructure.providers.celestrak.asyncio.sleep",
            new_callable=AsyncMock,
        ) as mock_sleep:
            await provider.fetch_tle_group("stations")

        mock_sleep.assert_called_once_with(120.0)

    @pytest.mark.anyio
    async def test_429_exhausts_retries(self) -> None:
        mock_client = AsyncMock()
        mock_client.is_closed = False
        mock_client.get = AsyncMock(return_value=_mock_response(429, ""))
        provider = _provider_with_mock(mock_client, max_retries=2)

        with (
            patch(
                "app.infrastructure.providers.celestrak.asyncio.sleep",
                new_callable=AsyncMock,
            ),
            pytest.raises(ProviderError, match="429"),
        ):
            await provider.fetch_tle_group("stations")


class TestRetryDelayValues:
    """Verify that actual delay values match _RETRY_DELAYS."""

    @pytest.mark.anyio
    async def test_timeout_retry_delays(self) -> None:
        mock_client = AsyncMock()
        mock_client.is_closed = False
        mock_client.get = AsyncMock(
            side_effect=[
                httpx.TimeoutException("timeout"),
                httpx.TimeoutException("timeout"),
                _mock_response(200, THREE_LINE_BLOCK),
            ]
        )
        provider = _provider_with_mock(mock_client, max_retries=3)

        with patch(
            "app.infrastructure.providers.celestrak.asyncio.sleep",
            new_callable=AsyncMock,
        ) as mock_sleep:
            await provider.fetch_tle_group("stations")

        assert mock_sleep.call_count == 2
        assert mock_sleep.call_args_list[0].args[0] == 1.0
        assert mock_sleep.call_args_list[1].args[0] == 3.0

    @pytest.mark.anyio
    async def test_server_error_retry_delays(self) -> None:
        mock_client = AsyncMock()
        mock_client.is_closed = False
        mock_client.get = AsyncMock(
            side_effect=[
                _mock_response(500, "error"),
                _mock_response(503, "error"),
                _mock_response(200, THREE_LINE_BLOCK),
            ]
        )
        provider = _provider_with_mock(mock_client, max_retries=3)

        with patch(
            "app.infrastructure.providers.celestrak.asyncio.sleep",
            new_callable=AsyncMock,
        ) as mock_sleep:
            await provider.fetch_tle_group("stations")

        assert mock_sleep.call_count == 2
        assert mock_sleep.call_args_list[0].args[0] == 1.0
        assert mock_sleep.call_args_list[1].args[0] == 3.0


class TestCancellation:
    """asyncio.CancelledError is not swallowed during retry."""

    @pytest.mark.anyio
    async def test_cancelled_during_retry_sleep(self) -> None:
        import asyncio

        mock_client = AsyncMock()
        mock_client.is_closed = False
        mock_client.get = AsyncMock(side_effect=httpx.TimeoutException("timeout"))
        provider = _provider_with_mock(mock_client, max_retries=3)

        with (
            patch(
                "app.infrastructure.providers.celestrak.asyncio.sleep",
                new_callable=AsyncMock,
                side_effect=asyncio.CancelledError,
            ),
            pytest.raises(asyncio.CancelledError),
        ):
            await provider.fetch_tle_group("stations")
