"""Tests for TLE parsing and validation."""

from __future__ import annotations

import pytest

from app.core.exceptions import TLEParseError
from app.domain.orbital.tle import (
    compute_checksum,
    parse_tle,
    parse_tle_batch,
    validate_checksum,
)
from tests.fixtures.tle.sample_tles import (
    ISS_ECCENTRICITY,
    ISS_INCLINATION,
    ISS_LINE1,
    ISS_LINE2,
    ISS_MEAN_MOTION,
    ISS_NAME,
    ISS_NORAD_ID,
    MALFORMED_BAD_CHECKSUM_L1,
    MALFORMED_BAD_LINE_NUMBER,
    MALFORMED_ID_MISMATCH_L2,
    MALFORMED_SHORT,
    SAT40967_LINE1,
    SAT40967_LINE2,
    SAT40967_NORAD_ID,
    THREE_LINE_BLOCK,
    TWO_LINE_BLOCK,
)


class TestChecksum:
    """TLE modulo-10 checksum computation and verification."""

    def test_iss_line1_checksum(self) -> None:
        assert compute_checksum(ISS_LINE1) == int(ISS_LINE1[68])

    def test_iss_line2_checksum(self) -> None:
        assert compute_checksum(ISS_LINE2) == int(ISS_LINE2[68])

    def test_sat40967_line1_checksum(self) -> None:
        assert compute_checksum(SAT40967_LINE1) == int(SAT40967_LINE1[68])

    def test_validate_checksum_passes_for_valid_line(self) -> None:
        validate_checksum(ISS_LINE1, 1)

    def test_validate_checksum_rejects_bad_checksum(self) -> None:
        with pytest.raises(TLEParseError, match="checksum mismatch"):
            validate_checksum(MALFORMED_BAD_CHECKSUM_L1, 1)

    def test_validate_checksum_rejects_short_line(self) -> None:
        with pytest.raises(TLEParseError, match="characters"):
            validate_checksum(MALFORMED_SHORT, 1)


class TestParseTLE:
    """Full TLE parsing into TLERecord."""

    def test_parse_iss_tle(self) -> None:
        record = parse_tle(ISS_LINE1, ISS_LINE2, name=ISS_NAME)
        assert record.norad_id == ISS_NORAD_ID
        assert record.name == ISS_NAME
        assert record.inclination_deg == pytest.approx(ISS_INCLINATION)
        assert record.eccentricity == pytest.approx(ISS_ECCENTRICITY)
        assert record.mean_motion_rev_day == pytest.approx(ISS_MEAN_MOTION)

    def test_parse_preserves_raw_lines(self) -> None:
        record = parse_tle(ISS_LINE1, ISS_LINE2)
        assert record.line1 == ISS_LINE1
        assert record.line2 == ISS_LINE2

    def test_parse_sat40967_tle(self) -> None:
        record = parse_tle(SAT40967_LINE1, SAT40967_LINE2)
        assert record.norad_id == SAT40967_NORAD_ID

    def test_epoch_is_utc_aware(self) -> None:
        record = parse_tle(ISS_LINE1, ISS_LINE2)
        assert record.epoch.tzinfo is not None

    def test_epoch_year_2024(self) -> None:
        record = parse_tle(ISS_LINE1, ISS_LINE2)
        assert record.epoch.year == 2024

    def test_source_is_recorded(self) -> None:
        record = parse_tle(ISS_LINE1, ISS_LINE2, source="celestrak:stations")
        assert record.source == "celestrak:stations"

    def test_eccentricity_in_valid_range(self) -> None:
        record = parse_tle(ISS_LINE1, ISS_LINE2)
        assert 0.0 <= record.eccentricity < 1.0

    def test_mean_motion_is_positive(self) -> None:
        record = parse_tle(ISS_LINE1, ISS_LINE2)
        assert record.mean_motion_rev_day > 0.0

    def test_classification_extracted(self) -> None:
        record = parse_tle(ISS_LINE1, ISS_LINE2)
        assert record.classification == "U"

    def test_intl_designator_extracted(self) -> None:
        record = parse_tle(ISS_LINE1, ISS_LINE2)
        assert record.intl_designator == "98067A"


class TestParseTLEErrors:
    """Malformed TLEs must be rejected with specific errors."""

    def test_rejects_short_line1(self) -> None:
        with pytest.raises(TLEParseError, match="length"):
            parse_tle(MALFORMED_SHORT, ISS_LINE2)

    def test_rejects_bad_checksum(self) -> None:
        with pytest.raises(TLEParseError, match="checksum"):
            parse_tle(MALFORMED_BAD_CHECKSUM_L1, ISS_LINE2)

    def test_rejects_wrong_line_number(self) -> None:
        with pytest.raises(TLEParseError, match="does not start with"):
            parse_tle(MALFORMED_BAD_LINE_NUMBER, ISS_LINE2)

    def test_rejects_norad_id_mismatch(self) -> None:
        with pytest.raises(TLEParseError, match="NORAD ID mismatch"):
            parse_tle(ISS_LINE1, MALFORMED_ID_MISMATCH_L2)

    def test_rejects_empty_lines(self) -> None:
        with pytest.raises(TLEParseError):
            parse_tle("", "")


class TestParseTLEBatch:
    """Batch parsing of multi-record TLE text blocks."""

    def test_parse_three_line_block(self) -> None:
        records, errors = parse_tle_batch(THREE_LINE_BLOCK)
        assert len(records) == 2
        assert len(errors) == 0
        assert records[0].norad_id == ISS_NORAD_ID
        assert records[0].name == ISS_NAME
        assert records[1].norad_id == SAT40967_NORAD_ID

    def test_parse_two_line_block(self) -> None:
        records, errors = parse_tle_batch(TWO_LINE_BLOCK)
        assert len(records) == 2
        assert len(errors) == 0

    def test_empty_input(self) -> None:
        records, errors = parse_tle_batch("")
        assert len(records) == 0
        assert len(errors) == 0

    def test_mixed_valid_and_invalid(self) -> None:
        block = f"{ISS_LINE1}\n{ISS_LINE2}\n{MALFORMED_SHORT}\n{SAT40967_LINE1}\n{SAT40967_LINE2}"
        records, errors = parse_tle_batch(block)
        assert len(records) == 2
        assert len(errors) == 1

    def test_source_propagated(self) -> None:
        records, _ = parse_tle_batch(TWO_LINE_BLOCK, source="celestrak:test")
        for record in records:
            assert record.source == "celestrak:test"
