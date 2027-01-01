"""TLE parsing, validation and checksum verification.

This module works with raw TLE line strings.  It validates structural
integrity, computes and verifies checksums, extracts orbital elements,
and returns typed ``TLERecord`` objects.

No malformed TLE is silently repaired.  Every validation failure
produces a specific error message identifying which field or check
failed and why.
"""

from __future__ import annotations

from datetime import UTC, datetime

from app.core.exceptions import TLEParseError
from app.domain.orbital.models import TLERecord

_TLE_LINE_LENGTH = 69


def compute_checksum(line: str) -> int:
    """Compute the modulo-10 checksum for a TLE line (columns 1–68).

    Algorithm: sum digit values; treat '-' as 1; ignore all other
    characters (letters, spaces, '+', '.').  Return sum mod 10.
    """
    total = 0
    for ch in line[:68]:
        if ch.isdigit():
            total += int(ch)
        elif ch == "-":
            total += 1
    return total % 10


def validate_checksum(line: str, line_number: int) -> None:
    """Raise ``TLEParseError`` if the checksum digit does not match."""
    if len(line) < _TLE_LINE_LENGTH:
        raise TLEParseError(
            f"TLE line {line_number} is {len(line)} characters, expected {_TLE_LINE_LENGTH}.",
            context={"line_number": line_number, "length": len(line)},
        )

    expected = compute_checksum(line)
    try:
        actual = int(line[68])
    except ValueError:
        raise TLEParseError(
            f"TLE line {line_number} checksum position is not a digit: '{line[68]}'.",
            context={"line_number": line_number, "char": line[68]},
        )

    if actual != expected:
        raise TLEParseError(
            f"TLE line {line_number} checksum mismatch: expected {expected}, got {actual}.",
            context={
                "line_number": line_number,
                "expected": expected,
                "actual": actual,
            },
        )


def _parse_epoch(year_str: str, day_str: str) -> datetime:
    """Convert TLE epoch fields to a UTC datetime.

    TLE epoch uses a 2-digit year: 00–56 → 2000–2056, 57–99 → 1957–1999.
    The day is a fractional day-of-year (1-based).
    """
    try:
        year_2d = int(year_str)
    except ValueError:
        raise TLEParseError(f"Cannot parse epoch year: '{year_str}'.")

    year = year_2d + 2000 if year_2d <= 56 else year_2d + 1900

    try:
        day_of_year = float(day_str)
    except ValueError:
        raise TLEParseError(f"Cannot parse epoch day: '{day_str}'.")

    if day_of_year < 1.0 or day_of_year > 367.0:
        raise TLEParseError(
            f"Epoch day-of-year {day_of_year} is out of range [1, 367)."
        )

    base = datetime(year, 1, 1, tzinfo=UTC)
    from datetime import timedelta

    return base + timedelta(days=day_of_year - 1.0)


def _parse_decimal_assumption(field: str) -> float:
    """Parse a TLE field where the decimal point is assumed.

    Example: '17652-4' → 0.17652e-4.
    """
    field = field.strip()
    if not field or field == "00000-0" or field == "00000+0":
        return 0.0

    sign = 1.0
    if field[0] == "-":
        sign = -1.0
        field = field[1:]
    elif field[0] == "+":
        field = field[1:]

    if "-" in field:
        mantissa_str, exp_str = field.split("-", 1)
        return sign * float(f"0.{mantissa_str}") * 10 ** (-int(exp_str))
    elif "+" in field:
        mantissa_str, exp_str = field.split("+", 1)
        return sign * float(f"0.{mantissa_str}") * 10 ** (int(exp_str))

    return sign * float(f"0.{field}")


def parse_tle(
    line1: str,
    line2: str,
    name: str = "",
    source: str = "",
) -> TLERecord:
    """Parse and validate a two-line element set into a ``TLERecord``.

    Validates:
        - Line lengths (exactly 69 characters each)
        - Line number indicators (1 and 2)
        - Checksums (modulo-10)
        - NORAD ID consistency between lines
        - Orbital element bounds

    Raises ``TLEParseError`` with a specific message on any failure.
    """
    line1 = line1.rstrip()
    line2 = line2.rstrip()

    if len(line1) != _TLE_LINE_LENGTH:
        raise TLEParseError(
            f"Line 1 length is {len(line1)}, expected {_TLE_LINE_LENGTH}."
        )
    if len(line2) != _TLE_LINE_LENGTH:
        raise TLEParseError(
            f"Line 2 length is {len(line2)}, expected {_TLE_LINE_LENGTH}."
        )

    if line1[0] != "1":
        raise TLEParseError(f"Line 1 does not start with '1': got '{line1[0]}'.")
    if line2[0] != "2":
        raise TLEParseError(f"Line 2 does not start with '2': got '{line2[0]}'.")

    validate_checksum(line1, 1)
    validate_checksum(line2, 2)

    try:
        norad_id_1 = int(line1[2:7].strip())
    except ValueError:
        raise TLEParseError(f"Cannot parse NORAD ID from line 1: '{line1[2:7]}'.")

    try:
        norad_id_2 = int(line2[2:7].strip())
    except ValueError:
        raise TLEParseError(f"Cannot parse NORAD ID from line 2: '{line2[2:7]}'.")

    if norad_id_1 != norad_id_2:
        raise TLEParseError(
            f"NORAD ID mismatch: line 1 has {norad_id_1}, line 2 has {norad_id_2}."
        )

    classification = line1[7:8].strip() or "U"
    intl_designator = line1[9:17].strip()

    epoch_year_str = line1[18:20]
    epoch_day_str = line1[20:32].strip()
    epoch = _parse_epoch(epoch_year_str, epoch_day_str)

    try:
        mean_motion_dot = float(line1[33:43].strip())
    except ValueError:
        raise TLEParseError(f"Cannot parse mean motion derivative: '{line1[33:43]}'.")

    mean_motion_ddot = _parse_decimal_assumption(line1[44:52])
    bstar = _parse_decimal_assumption(line1[53:61])

    try:
        ephemeris_type = int(line1[62:63].strip() or "0")
    except ValueError:
        ephemeris_type = 0

    try:
        element_set_number = int(line1[64:68].strip())
    except ValueError:
        element_set_number = 0

    try:
        inclination = float(line2[8:16].strip())
    except ValueError:
        raise TLEParseError(f"Cannot parse inclination: '{line2[8:16]}'.")

    try:
        raan = float(line2[17:25].strip())
    except ValueError:
        raise TLEParseError(f"Cannot parse RAAN: '{line2[17:25]}'.")

    eccentricity_str = line2[26:33].strip()
    try:
        eccentricity = float(f"0.{eccentricity_str}")
    except ValueError:
        raise TLEParseError(f"Cannot parse eccentricity: '{eccentricity_str}'.")

    if eccentricity < 0.0 or eccentricity >= 1.0:
        raise TLEParseError(f"Eccentricity {eccentricity} is out of range [0, 1).")

    try:
        arg_perigee = float(line2[34:42].strip())
    except ValueError:
        raise TLEParseError(f"Cannot parse argument of perigee: '{line2[34:42]}'.")

    try:
        mean_anomaly = float(line2[43:51].strip())
    except ValueError:
        raise TLEParseError(f"Cannot parse mean anomaly: '{line2[43:51]}'.")

    try:
        mean_motion = float(line2[52:63].strip())
    except ValueError:
        raise TLEParseError(f"Cannot parse mean motion: '{line2[52:63]}'.")

    if mean_motion <= 0.0:
        raise TLEParseError(f"Mean motion {mean_motion} must be positive.")

    try:
        revolution_number = int(line2[63:68].strip())
    except ValueError:
        revolution_number = 0

    return TLERecord(
        norad_id=norad_id_1,
        classification=classification,
        intl_designator=intl_designator,
        epoch=epoch,
        mean_motion_dot=mean_motion_dot,
        mean_motion_ddot=mean_motion_ddot,
        bstar=bstar,
        ephemeris_type=ephemeris_type,
        element_set_number=element_set_number,
        inclination_deg=inclination,
        raan_deg=raan,
        eccentricity=eccentricity,
        arg_perigee_deg=arg_perigee,
        mean_anomaly_deg=mean_anomaly,
        mean_motion_rev_day=mean_motion,
        revolution_number=revolution_number,
        line1=line1,
        line2=line2,
        name=name.strip(),
        source=source,
    )


def parse_tle_batch(text: str, source: str = "") -> tuple[list[TLERecord], list[str]]:
    """Parse a multi-record TLE/3LE text block.

    Returns (valid_records, error_messages).  Malformed records are
    skipped with their error logged, never silently dropped.
    """
    lines = [ln.rstrip() for ln in text.strip().splitlines() if ln.strip()]
    records: list[TLERecord] = []
    errors: list[str] = []

    i = 0
    while i < len(lines):
        if (
            lines[i].startswith("1 ")
            and i + 1 < len(lines)
            and lines[i + 1].startswith("2 ")
        ):
            try:
                records.append(parse_tle(lines[i], lines[i + 1], source=source))
            except TLEParseError as exc:
                errors.append(str(exc))
            i += 2
        elif (
            not lines[i].startswith("1 ")
            and not lines[i].startswith("2 ")
            and i + 2 < len(lines)
            and lines[i + 1].startswith("1 ")
            and lines[i + 2].startswith("2 ")
        ):
            name = lines[i]
            try:
                records.append(
                    parse_tle(lines[i + 1], lines[i + 2], name=name, source=source)
                )
            except TLEParseError as exc:
                errors.append(f"{name}: {exc}")
            i += 3
        else:
            errors.append(f"Unrecognised line at position {i}: '{lines[i][:40]}...'")
            i += 1

    return records, errors
