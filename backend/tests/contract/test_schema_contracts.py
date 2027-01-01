"""Contract tests — verify Pydantic schemas match frontend data-contracts.md.

These tests ensure that serialised response shapes use the camelCase
field names the frontend expects.  They do NOT hit the network.
"""

from __future__ import annotations

from app.schemas.common import ErrorResponse, Vector3Schema
from app.schemas.conjunctions import (
    ConjunctionEventSchema,
    ConjunctionsResponse,
    ConjunctionsSummary,
)
from app.schemas.ingestion import (
    IngestionRecordSchema,
    IngestionResponse,
    IngestionSummary,
)
from app.schemas.propagation import PropagationPositionSchema, PropagationResponse
from app.schemas.risk import RiskAssessmentSchema, RiskResponse, RiskSummary
from app.schemas.tracking import TrackingObjectSchema, TrackingResponse, TrackingSummary


class TestTrackingContract:
    def test_summary_field_names(self) -> None:
        s = TrackingSummary(totalObjects=10, activeSatellites=8, debrisObjects=2)
        d = s.model_dump()
        assert "totalObjects" in d
        assert "activeSatellites" in d
        assert "debrisObjects" in d

    def test_object_field_names(self) -> None:
        obj = TrackingObjectSchema(
            noradId=25544,
            name="ISS",
            inclinationDeg=51.6,
            raanDeg=33.5,
            eccentricity=0.0005,
            meanMotionRevDay=15.5,
            tleAgeHours=1.2,
            epoch="2024-02-04T12:25:16+00:00",
            source="celestrak",
        )
        d = obj.model_dump()
        assert "noradId" in d
        assert "inclinationDeg" in d
        assert "meanMotionRevDay" in d
        assert "tleAgeHours" in d
        assert "covarianceStatus" in d

    def test_response_shape(self) -> None:
        resp = TrackingResponse(
            summary=TrackingSummary(totalObjects=0, activeSatellites=0, debrisObjects=0),
            objects=[],
        )
        d = resp.model_dump()
        assert "summary" in d
        assert "objects" in d

    def test_optional_geodetic_fields(self) -> None:
        obj = TrackingObjectSchema(
            noradId=25544,
            name="ISS",
            inclinationDeg=51.6,
            raanDeg=33.5,
            eccentricity=0.0005,
            meanMotionRevDay=15.5,
            tleAgeHours=1.2,
            epoch="2024-02-04T12:25:16+00:00",
            source="celestrak",
        )
        d = obj.model_dump()
        assert d["latitudeDeg"] is None
        assert d["longitudeDeg"] is None
        assert d["altitudeKm"] is None


class TestPropagationContract:
    def test_position_field_names(self) -> None:
        pos = PropagationPositionSchema(
            noradId=25544,
            timestamp="2024-02-04T12:25:16+00:00",
            positionKm=Vector3Schema(x=1.0, y=2.0, z=3.0),
            velocityKmS=Vector3Schema(x=0.1, y=0.2, z=0.3),
        )
        d = pos.model_dump()
        assert "noradId" in d
        assert "positionKm" in d
        assert "velocityKmS" in d
        assert isinstance(d["positionKm"], dict)
        assert "x" in d["positionKm"]

    def test_response_shape(self) -> None:
        resp = PropagationResponse(positions=[])
        d = resp.model_dump()
        assert "positions" in d
        assert isinstance(d["positions"], list)


class TestConjunctionsContract:
    def test_event_field_names(self) -> None:
        ev = ConjunctionEventSchema(
            eventId="evt-1",
            primaryObject=25544,
            secondaryObject=40967,
            tca="2024-02-04T12:25:16+00:00",
            missDistanceKm=3.5,
            relativeVelocityKmS=10.2,
            tier="warning",
        )
        d = ev.model_dump()
        assert "eventId" in d
        assert "primaryObject" in d
        assert "secondaryObject" in d
        assert "missDistanceKm" in d
        assert "relativeVelocityKmS" in d
        assert "tier" in d
        assert d["collisionProbability"] is None
        assert d["combinedHbrM"] is None

    def test_summary_field_names(self) -> None:
        s = ConjunctionsSummary(
            totalEvents=5, screenedPairs=10, closeApproaches=5, criticalCount=1
        )
        d = s.model_dump()
        assert "totalEvents" in d
        assert "screenedPairs" in d
        assert "criticalCount" in d

    def test_response_shape(self) -> None:
        resp = ConjunctionsResponse(
            summary=ConjunctionsSummary(
                totalEvents=0, screenedPairs=0, closeApproaches=0, criticalCount=0
            ),
            events=[],
        )
        d = resp.model_dump()
        assert "summary" in d
        assert "events" in d


class TestRiskContract:
    def test_assessment_field_names(self) -> None:
        a = RiskAssessmentSchema(
            eventId="evt-1",
            riskScore="high",
            missDistanceKm=0.5,
            riskDriver="Very close approach",
            tier="high",
        )
        d = a.model_dump()
        assert "eventId" in d
        assert "riskScore" in d
        assert "missDistanceKm" in d
        assert "riskDriver" in d
        assert "tier" in d
        assert d["collisionProbability"] is None

    def test_summary_field_names(self) -> None:
        s = RiskSummary(
            totalAssessed=5,
            actionableCount=2,
            methodologyVersion="geometric-v1.0.0",
        )
        d = s.model_dump()
        assert "totalAssessed" in d
        assert "actionableCount" in d
        assert "methodologyVersion" in d
        assert d["auroc"] is None

    def test_response_shape(self) -> None:
        resp = RiskResponse(
            summary=RiskSummary(
                totalAssessed=0,
                actionableCount=0,
                methodologyVersion="geometric-v1.0.0",
            ),
            assessments=[],
        )
        d = resp.model_dump()
        assert "summary" in d
        assert "assessments" in d


class TestIngestionContract:
    def test_record_field_names(self) -> None:
        r = IngestionRecordSchema(
            id="rec-1",
            timestamp="2024-02-04T12:25:16+00:00",
            level="info",
            message="Ingested 10 TLEs",
            status="success",
        )
        d = r.model_dump()
        assert "id" in d
        assert "timestamp" in d
        assert "level" in d
        assert "message" in d

    def test_summary_field_names(self) -> None:
        s = IngestionSummary(status="idle")
        d = s.model_dump()
        assert "status" in d
        assert d["latencyMs"] is None

    def test_response_shape(self) -> None:
        resp = IngestionResponse(
            summary=IngestionSummary(status="idle"),
            records=[],
        )
        d = resp.model_dump()
        assert "summary" in d
        assert "records" in d


class TestErrorResponse:
    def test_shape(self) -> None:
        e = ErrorResponse(error="not_found", detail="Object not found.")
        d = e.model_dump()
        assert "error" in d
        assert "detail" in d
