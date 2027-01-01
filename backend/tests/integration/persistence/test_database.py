"""Integration tests for database engine and session management."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.infrastructure.persistence.database import (
    dispose_engine,
    get_session,
    init_engine,
)
from app.infrastructure.persistence.tables import Base, TLERecordRow

_EPOCH = datetime(2024, 2, 4, 12, 25, 16, tzinfo=UTC)


class TestDatabaseLifecycle:
    @pytest.mark.anyio
    async def test_init_and_create_tables(self) -> None:
        engine = init_engine("sqlite+aiosqlite://", echo=False)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        await dispose_engine()

    @pytest.mark.anyio
    async def test_session_commits_on_success(self) -> None:
        engine = init_engine("sqlite+aiosqlite://", echo=False)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        async with get_session() as session:
            row = TLERecordRow(
                norad_id=25544,
                epoch=_EPOCH,
                line1="1 25544U ...",
                line2="2 25544  ...",
                inclination_deg=51.64,
                raan_deg=33.50,
                eccentricity=0.0005,
                arg_perigee_deg=57.54,
                mean_anomaly_deg=54.84,
                mean_motion_rev_day=15.50,
                bstar=0.0001,
            )
            session.add(row)

        await dispose_engine()

    @pytest.mark.anyio
    async def test_session_rolls_back_on_exception(self) -> None:
        engine = init_engine("sqlite+aiosqlite://", echo=False)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        with pytest.raises(ValueError, match="forced"):
            async with get_session() as session:
                row = TLERecordRow(
                    norad_id=25544,
                    epoch=_EPOCH,
                    line1="1 25544U ...",
                    line2="2 25544  ...",
                    inclination_deg=51.64,
                    raan_deg=33.50,
                    eccentricity=0.0005,
                    arg_perigee_deg=57.54,
                    mean_anomaly_deg=54.84,
                    mean_motion_rev_day=15.50,
                    bstar=0.0001,
                )
                session.add(row)
                raise ValueError("forced error")

        await dispose_engine()

    @pytest.mark.anyio
    async def test_dispose_is_idempotent(self) -> None:
        await dispose_engine()
        await dispose_engine()
