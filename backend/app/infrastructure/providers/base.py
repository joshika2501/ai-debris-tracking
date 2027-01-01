"""Abstract provider interface for orbital data sources.

Uses ``Protocol`` instead of ABC so that adapters don't need to inherit
from a base class — they just need to implement the method signatures.
This allows easier testing with mock objects and future adapters.
"""

from __future__ import annotations

from typing import Protocol

from app.domain.orbital.models import TLERecord


class TLEProvider(Protocol):
    """Interface for external TLE data providers."""

    @property
    def name(self) -> str:
        """Human-readable provider name for logging and provenance."""
        ...

    async def fetch_tle_group(self, group: str) -> list[TLERecord]:
        """Retrieve TLE records for a named satellite group.

        Parameters
        ----------
        group:
            Provider-specific group identifier (e.g. ``"stations"``
            for CelesTrak, a query path for Space-Track).

        Returns a list of validated TLERecords.  Provider-level
        failures raise ``ProviderError``.  Individual malformed
        records within a successful response are skipped and logged.
        """
        ...

    async def fetch_tle_by_norad_id(self, norad_id: int) -> TLERecord | None:
        """Retrieve TLE for a single satellite by NORAD catalog number.

        Returns ``None`` if the object is not found.  Provider-level
        failures raise ``ProviderError``.
        """
        ...
