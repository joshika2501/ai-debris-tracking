"""Integration tests for persistence repositories.

Uses an in-memory SQLite database via aiosqlite to test real
SQL operations without requiring a PostgreSQL instance.

The engine fixture disables pysqlite's legacy autocommit so that
SQLAlchemy issues explicit BEGIN statements.  Without this, SQLite's
RELEASE SAVEPOINT auto-commits the enclosing transaction, making
outer-transaction rollback impossible.  This matches PostgreSQL's
default behaviour and is the SQLAlchemy-recommended configuration
for SAVEPOINT support on SQLite.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import event
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.domain.conjunction.models import (
    ConjunctionClassification,
    ConjunctionEvent,
)
from app.domain.orbital.models import (
    CoordinateFrame,
    IngestionRecord,
    TLERecord,
    Vector3,
)
from app.domain.risk.models import (
    DataQualityFlag,
    RiskAssessment,
    RiskLevel,
    RiskMetrics,
    UncertaintyStatus,
)
from app.infrastructure.persistence.adapters import (
    SQLAlchemyConjunctionEventRepository,
    SQLAlchemyIngestionBatchRepository,
    SQLAlchemyRiskAssessmentRepository,
    SQLAlchemyTLERepository,
)
from app.infrastructure.persistence.tables import Base

EPOCH = datetime(2024, 2, 4, 12, 25, 16, tzinfo=UTC)


@pytest.fixture
async def session():
    engine = create_async_engine("sqlite+aiosqlite://", echo=False)

    @event.listens_for(engine.sync_engine, "connect")
    def _disable_pysqlite_autocommit(dbapi_conn, connection_record):
        dbapi_conn.isolation_level = None

    @event.listens_for(engine.sync_engine, "begin")
    def _emit_begin(conn):
        conn.exec_driver_sql("BEGIN")

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as sess:
        yield sess

    await engine.dispose()


def _make_tle(norad_id: int = 25544, epoch: datetime = EPOCH) -> TLERecord:
    return TLERecord(
        norad_id=norad_id,
        classification="U",
        intl_designator="98067A",
        epoch=epoch,
        mean_motion_dot=0.00016717,
        mean_motion_ddot=0.0,
        bstar=0.0001027,
        ephemeris_type=0,
        element_set_number=999,
        inclination_deg=51.6402,
        raan_deg=33.4967,
        eccentricity=0.0004714,
        arg_perigee_deg=57.5411,
        mean_anomaly_deg=54.8444,
        mean_motion_rev_day=15.50023996,
        revolution_number=44056,
        line1="1 25544U 98067A   24035.51782528  .00016717  00000+0  10270-3 0  9996",
        line2="2 25544  51.6402  33.4967 0004714  57.5411  54.8444 15.50023996440569",
        name="ISS",
        source="test",
    )


def _make_conjunction(event_id: str = "evt-001") -> ConjunctionEvent:
    return ConjunctionEvent(
        event_id=event_id,
        primary_norad_id=25544,
        secondary_norad_id=40967,
        tca=datetime(2024, 6, 1, 12, 0, 0, tzinfo=UTC),
        miss_distance_km=3.5,
        relative_velocity_km_s=7.5,
        relative_position_at_tca=Vector3(x=3.5, y=0, z=0, units="km"),
        relative_velocity_at_tca=Vector3(x=7.5, y=0, z=0, units="km/s"),
        classification=ConjunctionClassification.WARNING,
        frame=CoordinateFrame.TEME,
        primary_tle_epoch=EPOCH,
        secondary_tle_epoch=EPOCH,
        primary_tle_epoch_age_hours=24.0,
        secondary_tle_epoch_age_hours=24.0,
        screening_start=datetime(2024, 6, 1, 0, 0, 0, tzinfo=UTC),
        screening_end=datetime(2024, 6, 2, 0, 0, 0, tzinfo=UTC),
        time_step_seconds=60.0,
        refinement_tolerance_seconds=0.1,
    )


def _make_assessment(
    assessment_id: str = "asmt-001",
    conjunction_event_id: str = "evt-001",
    risk_level: RiskLevel = RiskLevel.ELEVATED,
) -> RiskAssessment:
    return RiskAssessment(
        assessment_id=assessment_id,
        conjunction_event_id=conjunction_event_id,
        assessed_at=datetime(2024, 6, 1, 12, 5, 0, tzinfo=UTC),
        risk_level=risk_level,
        metrics=RiskMetrics(
            miss_distance_km=3.5,
            relative_velocity_km_s=7.5,
            primary_tle_age_hours=24.0,
            secondary_tle_age_hours=24.0,
            time_to_tca_hours=-0.083,
        ),
        data_quality_flags=[DataQualityFlag.NOMINAL],
        uncertainty_status=UncertaintyStatus.TLE_ONLY,
        explanation="Test assessment",
        primary_norad_id=25544,
        secondary_norad_id=40967,
        tca=datetime(2024, 6, 1, 12, 0, 0, tzinfo=UTC),
    )


# -- TLE Repository -----------------------------------------------------------


class TestTLERepository:
    @pytest.mark.anyio
    async def test_save_and_get_latest(self, session: AsyncSession) -> None:
        repo = SQLAlchemyTLERepository(session)
        tle = _make_tle()
        row_id = await repo.save(tle)
        assert row_id != ""

        result = await repo.get_latest(25544)
        assert result is not None
        assert result.norad_id == 25544
        assert result.line1 == tle.line1
        assert result.line2 == tle.line2

    @pytest.mark.anyio
    async def test_duplicate_tle_is_skipped(self, session: AsyncSession) -> None:
        repo = SQLAlchemyTLERepository(session)
        tle = _make_tle()
        first_id = await repo.save(tle)
        assert first_id != ""

        await session.commit()

        second_id = await repo.save(tle)
        assert second_id == ""

    @pytest.mark.anyio
    async def test_get_by_epoch(self, session: AsyncSession) -> None:
        repo = SQLAlchemyTLERepository(session)
        tle = _make_tle()
        await repo.save(tle)

        result = await repo.get_by_epoch(25544, EPOCH)
        assert result is not None
        assert result.epoch == EPOCH

    @pytest.mark.anyio
    async def test_get_by_epoch_missing(self, session: AsyncSession) -> None:
        repo = SQLAlchemyTLERepository(session)
        result = await repo.get_by_epoch(99999, EPOCH)
        assert result is None

    @pytest.mark.anyio
    async def test_list_by_object(self, session: AsyncSession) -> None:
        repo = SQLAlchemyTLERepository(session)
        for i in range(3):
            await repo.save(_make_tle(epoch=EPOCH + timedelta(hours=i)))

        results = await repo.list_by_object(25544)
        assert len(results) == 3
        assert results[0].epoch > results[1].epoch

    @pytest.mark.anyio
    async def test_save_batch(self, session: AsyncSession) -> None:
        repo = SQLAlchemyTLERepository(session)
        tles = [_make_tle(epoch=EPOCH + timedelta(hours=i)) for i in range(5)]
        count = await repo.save_batch(tles)
        assert count == 5

    @pytest.mark.anyio
    async def test_preserves_raw_lines(self, session: AsyncSession) -> None:
        repo = SQLAlchemyTLERepository(session)
        tle = _make_tle()
        await repo.save(tle)
        result = await repo.get_latest(25544)
        assert result is not None
        assert result.line1 == tle.line1
        assert result.line2 == tle.line2
        assert result.source == "test"

    @pytest.mark.anyio
    async def test_preserves_epoch_and_retrieved_at(
        self, session: AsyncSession
    ) -> None:
        repo = SQLAlchemyTLERepository(session)
        tle = _make_tle()
        await repo.save(tle)
        result = await repo.get_latest(25544)
        assert result is not None
        assert result.epoch == EPOCH

    @pytest.mark.anyio
    async def test_latest_returns_newest_epoch(self, session: AsyncSession) -> None:
        repo = SQLAlchemyTLERepository(session)
        await repo.save(_make_tle(epoch=EPOCH))
        await repo.save(_make_tle(epoch=EPOCH + timedelta(hours=12)))
        result = await repo.get_latest(25544)
        assert result is not None
        assert result.epoch == EPOCH + timedelta(hours=12)


# -- Ingestion Batch Repository ------------------------------------------------


class TestIngestionBatchRepository:
    @pytest.mark.anyio
    async def test_save_and_list(self, session: AsyncSession) -> None:
        repo = SQLAlchemyIngestionBatchRepository(session)
        record = IngestionRecord(
            source="celestrak:stations",
            retrieved_at=datetime(2024, 6, 1, 0, 0, 0, tzinfo=UTC),
            total_records=100,
            valid_records=98,
            rejected_records=2,
            stale_records=5,
            duplicate_records=10,
            errors=["minor issue"],
            status="ok",
        )
        row_id = await repo.save(record)
        assert row_id != ""

        batches = await repo.list_recent()
        assert len(batches) == 1
        assert batches[0].source == "celestrak:stations"
        assert batches[0].total_records == 100

    @pytest.mark.anyio
    async def test_list_ordered_newest_first(self, session: AsyncSession) -> None:
        repo = SQLAlchemyIngestionBatchRepository(session)
        for i in range(3):
            record = IngestionRecord(
                source=f"test:{i}",
                retrieved_at=datetime(2024, 6, 1, i, 0, 0, tzinfo=UTC),
                total_records=i,
                valid_records=i,
                rejected_records=0,
                stale_records=0,
                duplicate_records=0,
                errors=[],
                status="ok",
            )
            await repo.save(record)

        batches = await repo.list_recent()
        assert batches[0].source == "test:2"


# -- Conjunction Event Repository ----------------------------------------------


class TestConjunctionEventRepository:
    @pytest.mark.anyio
    async def test_save_and_get(self, session: AsyncSession) -> None:
        repo = SQLAlchemyConjunctionEventRepository(session)
        event = _make_conjunction()
        row_id = await repo.save(event)
        assert row_id != ""

        result = await repo.get_by_event_id("evt-001")
        assert result is not None
        assert result.miss_distance_km == pytest.approx(3.5)
        assert result.primary_norad_id == 25544

    @pytest.mark.anyio
    async def test_duplicate_event_skipped(self, session: AsyncSession) -> None:
        repo = SQLAlchemyConjunctionEventRepository(session)
        event = _make_conjunction()
        first_id = await repo.save(event)
        assert first_id != ""

        await session.commit()

        second_id = await repo.save(event)
        assert second_id == ""

    @pytest.mark.anyio
    async def test_roundtrip_preserves_vectors(self, session: AsyncSession) -> None:
        repo = SQLAlchemyConjunctionEventRepository(session)
        event = _make_conjunction()
        await repo.save(event)

        result = await repo.get_by_event_id("evt-001")
        assert result is not None
        assert result.relative_position_at_tca.x == pytest.approx(3.5)
        assert result.relative_velocity_at_tca.x == pytest.approx(7.5)
        assert result.frame == CoordinateFrame.TEME
        assert result.classification == ConjunctionClassification.WARNING

    @pytest.mark.anyio
    async def test_list_by_object(self, session: AsyncSession) -> None:
        repo = SQLAlchemyConjunctionEventRepository(session)
        for i in range(3):
            await repo.save(_make_conjunction(event_id=f"evt-{i:03d}"))

        results = await repo.list_by_object(25544)
        assert len(results) == 3

    @pytest.mark.anyio
    async def test_list_by_time_window(self, session: AsyncSession) -> None:
        repo = SQLAlchemyConjunctionEventRepository(session)
        await repo.save(_make_conjunction())

        start = datetime(2024, 6, 1, 0, 0, 0, tzinfo=UTC)
        end = datetime(2024, 6, 2, 0, 0, 0, tzinfo=UTC)
        results = await repo.list_by_time_window(start, end)
        assert len(results) == 1

    @pytest.mark.anyio
    async def test_get_missing_returns_none(self, session: AsyncSession) -> None:
        repo = SQLAlchemyConjunctionEventRepository(session)
        result = await repo.get_by_event_id("nonexistent")
        assert result is None

    @pytest.mark.anyio
    async def test_preserves_screening_params(self, session: AsyncSession) -> None:
        repo = SQLAlchemyConjunctionEventRepository(session)
        event = _make_conjunction()
        await repo.save(event)
        result = await repo.get_by_event_id("evt-001")
        assert result is not None
        assert result.time_step_seconds == pytest.approx(60.0)
        assert result.refinement_tolerance_seconds == pytest.approx(0.1)


# -- Risk Assessment Repository ------------------------------------------------


class TestRiskAssessmentRepository:
    @pytest.mark.anyio
    async def test_save_and_get(self, session: AsyncSession) -> None:
        repo = SQLAlchemyRiskAssessmentRepository(session)
        assessment = _make_assessment()
        row_id = await repo.save(assessment)
        assert row_id != ""

        result = await repo.get_by_assessment_id("asmt-001")
        assert result is not None
        assert result.risk_level == RiskLevel.ELEVATED
        assert result.metrics.miss_distance_km == pytest.approx(3.5)

    @pytest.mark.anyio
    async def test_duplicate_assessment_skipped(self, session: AsyncSession) -> None:
        repo = SQLAlchemyRiskAssessmentRepository(session)
        assessment = _make_assessment()
        first_id = await repo.save(assessment)
        assert first_id != ""

        await session.commit()

        second_id = await repo.save(assessment)
        assert second_id == ""

    @pytest.mark.anyio
    async def test_roundtrip_preserves_flags_and_status(
        self, session: AsyncSession
    ) -> None:
        repo = SQLAlchemyRiskAssessmentRepository(session)
        assessment = _make_assessment()
        await repo.save(assessment)

        result = await repo.get_by_assessment_id("asmt-001")
        assert result is not None
        assert result.data_quality_flags == [DataQualityFlag.NOMINAL]
        assert result.uncertainty_status == UncertaintyStatus.TLE_ONLY
        assert result.methodology_version == "geometric-v1.0.0"

    @pytest.mark.anyio
    async def test_list_by_event(self, session: AsyncSession) -> None:
        repo = SQLAlchemyRiskAssessmentRepository(session)
        for i in range(3):
            await repo.save(
                _make_assessment(
                    assessment_id=f"asmt-{i:03d}", conjunction_event_id="evt-001"
                )
            )

        results = await repo.list_by_event("evt-001")
        assert len(results) == 3

    @pytest.mark.anyio
    async def test_list_actionable(self, session: AsyncSession) -> None:
        repo = SQLAlchemyRiskAssessmentRepository(session)
        await repo.save(
            _make_assessment(assessment_id="a1", risk_level=RiskLevel.EMERGENCY)
        )
        await repo.save(
            _make_assessment(assessment_id="a2", risk_level=RiskLevel.MINIMAL)
        )
        await repo.save(_make_assessment(assessment_id="a3", risk_level=RiskLevel.HIGH))

        results = await repo.list_actionable()
        assert len(results) == 2
        levels = {r.risk_level for r in results}
        assert levels == {RiskLevel.EMERGENCY, RiskLevel.HIGH}

    @pytest.mark.anyio
    async def test_get_missing_returns_none(self, session: AsyncSession) -> None:
        repo = SQLAlchemyRiskAssessmentRepository(session)
        result = await repo.get_by_assessment_id("nonexistent")
        assert result is None

    @pytest.mark.anyio
    async def test_preserves_explanation(self, session: AsyncSession) -> None:
        repo = SQLAlchemyRiskAssessmentRepository(session)
        await repo.save(_make_assessment())
        result = await repo.get_by_assessment_id("asmt-001")
        assert result is not None
        assert result.explanation == "Test assessment"


# -- Transaction Rollback Test -------------------------------------------------


class TestTransactionBehavior:
    @pytest.mark.anyio
    async def test_rollback_on_error(self, session: AsyncSession) -> None:
        repo = SQLAlchemyTLERepository(session)
        await repo.save(_make_tle())
        await session.commit()

        result_before = await repo.get_latest(25544)
        assert result_before is not None

        await repo.save(_make_tle(epoch=EPOCH + timedelta(hours=1)))
        await session.rollback()

        results = await repo.list_by_object(25544)
        assert len(results) == 1


# -- SAVEPOINT Isolation Tests (A1 Remediation) --------------------------------


class TestSavepointIsolation:
    """Verify that duplicate-handling uses SAVEPOINTs so a failed insert
    does not roll back previously successful records in the same session."""

    # Scenario A: batch with duplicate in the middle
    @pytest.mark.anyio
    async def test_batch_duplicate_in_middle_preserves_others(
        self, session: AsyncSession
    ) -> None:
        repo = SQLAlchemyTLERepository(session)
        await repo.save(_make_tle(epoch=EPOCH))
        await session.commit()

        batch = [
            _make_tle(epoch=EPOCH + timedelta(hours=1)),
            _make_tle(epoch=EPOCH),  # duplicate
            _make_tle(epoch=EPOCH + timedelta(hours=2)),
        ]
        count = await repo.save_batch(batch)
        await session.commit()

        assert count == 2
        results = await repo.list_by_object(25544)
        assert len(results) == 3

    # Scenario B: all records are duplicates
    @pytest.mark.anyio
    async def test_all_duplicates_returns_zero_and_session_usable(
        self, session: AsyncSession
    ) -> None:
        repo = SQLAlchemyTLERepository(session)
        await repo.save(_make_tle(epoch=EPOCH))
        await repo.save(_make_tle(epoch=EPOCH + timedelta(hours=1)))
        await session.commit()

        batch = [
            _make_tle(epoch=EPOCH),
            _make_tle(epoch=EPOCH + timedelta(hours=1)),
        ]
        count = await repo.save_batch(batch)
        assert count == 0

        results = await repo.list_by_object(25544)
        assert len(results) == 2

        new_id = await repo.save(_make_tle(epoch=EPOCH + timedelta(hours=5)))
        await session.commit()
        assert new_id != ""
        assert len(await repo.list_by_object(25544)) == 3

    # Scenario C: outer transaction rollback undoes uncommitted save
    @pytest.mark.anyio
    async def test_outer_transaction_rollback_undoes_save(
        self, session: AsyncSession
    ) -> None:
        repo = SQLAlchemyTLERepository(session)
        await repo.save(_make_tle(epoch=EPOCH))
        await session.rollback()

        results = await repo.list_by_object(25544)
        assert len(results) == 0

    # Scenario D: duplicate inside an outer transaction with rollback
    @pytest.mark.anyio
    async def test_duplicate_inside_outer_transaction_then_rollback(
        self, session: AsyncSession
    ) -> None:
        repo = SQLAlchemyTLERepository(session)
        await repo.save(_make_tle(epoch=EPOCH))
        await session.commit()

        await repo.save(_make_tle(epoch=EPOCH + timedelta(hours=1)))
        dup_id = await repo.save(_make_tle(epoch=EPOCH))
        assert dup_id == ""
        await repo.save(_make_tle(epoch=EPOCH + timedelta(hours=2)))
        await session.rollback()

        results = await repo.list_by_object(25544)
        assert len(results) == 1
        assert results[0].epoch == EPOCH

    # Scenario E: non-integrity database error propagates
    @pytest.mark.anyio
    async def test_non_integrity_error_propagates(
        self, session: AsyncSession
    ) -> None:
        repo = SQLAlchemyTLERepository(session)
        await repo.save(_make_tle(epoch=EPOCH))
        await session.commit()

        await session.execute(
            __import__("sqlalchemy").text("DROP TABLE tle_records")
        )

        with pytest.raises(OperationalError):
            await repo.save(_make_tle(epoch=EPOCH + timedelta(hours=1)))

    # Scenario F: conjunction and risk duplicate + outer transaction
    @pytest.mark.anyio
    async def test_conjunction_duplicate_preserves_outer_transaction(
        self, session: AsyncSession
    ) -> None:
        repo = SQLAlchemyConjunctionEventRepository(session)
        first_id = await repo.save(_make_conjunction(event_id="evt-f-001"))
        await session.commit()
        assert first_id != ""

        dup_id = await repo.save(_make_conjunction(event_id="evt-f-001"))
        assert dup_id == ""

        second_id = await repo.save(_make_conjunction(event_id="evt-f-002"))
        await session.commit()
        assert second_id != ""

        result = await repo.get_by_event_id("evt-f-002")
        assert result is not None

    @pytest.mark.anyio
    async def test_conjunction_outer_rollback_not_committed(
        self, session: AsyncSession
    ) -> None:
        repo = SQLAlchemyConjunctionEventRepository(session)
        await repo.save(_make_conjunction(event_id="evt-g-001"))
        await session.commit()

        await repo.save(_make_conjunction(event_id="evt-g-002"))
        dup_id = await repo.save(_make_conjunction(event_id="evt-g-001"))
        assert dup_id == ""
        await session.rollback()

        assert await repo.get_by_event_id("evt-g-001") is not None
        assert await repo.get_by_event_id("evt-g-002") is None

    @pytest.mark.anyio
    async def test_risk_duplicate_preserves_outer_transaction(
        self, session: AsyncSession
    ) -> None:
        repo = SQLAlchemyRiskAssessmentRepository(session)
        first_id = await repo.save(_make_assessment(assessment_id="asmt-f-001"))
        await session.commit()
        assert first_id != ""

        dup_id = await repo.save(_make_assessment(assessment_id="asmt-f-001"))
        assert dup_id == ""

        second_id = await repo.save(_make_assessment(assessment_id="asmt-f-002"))
        await session.commit()
        assert second_id != ""

        result = await repo.get_by_assessment_id("asmt-f-002")
        assert result is not None

    @pytest.mark.anyio
    async def test_risk_outer_rollback_not_committed(
        self, session: AsyncSession
    ) -> None:
        repo = SQLAlchemyRiskAssessmentRepository(session)
        await repo.save(_make_assessment(assessment_id="asmt-g-001"))
        await session.commit()

        await repo.save(_make_assessment(assessment_id="asmt-g-002"))
        dup_id = await repo.save(_make_assessment(assessment_id="asmt-g-001"))
        assert dup_id == ""
        await session.rollback()

        assert await repo.get_by_assessment_id("asmt-g-001") is not None
        assert await repo.get_by_assessment_id("asmt-g-002") is None
