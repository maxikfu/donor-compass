from datetime import date
from pathlib import Path

import pytest

from donor_compass.exports import (
    BadValueError,
    ExportKind,
    MissingValueError,
    UnknownExportError,
    day,
    detect,
    flag,
    number,
    read_export,
    required_day,
    required_text,
    text,
    whole,
)
from tests.sample_exports import CONTACTS, GIFTS


def test_text_parsers() -> None:
    assert text("  a ") == "a"
    assert text("  ") is None
    assert required_text(" b ") == "b"
    with pytest.raises(MissingValueError):
        required_text(" ")


def test_flag() -> None:
    assert flag("Yes") is True
    assert flag("no") is False
    assert flag("") is None
    with pytest.raises(BadValueError):
        flag("maybe")


def test_numbers() -> None:
    assert number("$1,250.50") == pytest.approx(1250.5)
    assert number("") is None
    with pytest.raises(BadValueError):
        number("lots")
    assert whole("7") == 7
    assert whole("") is None
    with pytest.raises(BadValueError):
        whole("7.5")


def test_days() -> None:
    assert day("2026-12-08") == date(2026, 12, 8)
    assert day("") is None
    with pytest.raises(BadValueError):
        day("12/08/2026")
    assert required_day("2026-01-01") == date(2026, 1, 1)
    with pytest.raises(MissingValueError):
        required_day("")


def test_detect_picks_the_complete_match() -> None:
    header = GIFTS.splitlines()[0].split(",")
    assert detect([*header, "display_name"]).kind is ExportKind.GIFTS


def test_detect_explains_a_short_miss() -> None:
    header = CONTACTS.splitlines()[0].split(",")[:-1]
    with pytest.raises(
        UnknownExportError, match=r"contacts, which is missing: outcome$"
    ):
        detect(header)


def test_detect_truncates_a_long_miss() -> None:
    with pytest.raises(UnknownExportError, match=r"and \d+ more$"):
        detect(["constituent_id"])


def test_read_export_collects_problems(tmp_path: Path) -> None:
    path = tmp_path / "gifts.csv"
    header = GIFTS.splitlines()[0]
    path.write_text(
        f"{header}\nG1,C1,2026-01-01,abc,,,,,yes,\n,,,,,,,,,\nG2,,2026-01-02,5,,,,,no,\n"
    )
    parsed = read_export(path)
    assert parsed.rows == ()
    assert parsed.problems == (
        "row 2: amount is not a valid value",
        "row 4: constituent_id is empty but required",
    )


def test_read_export_parses_rows(tmp_path: Path) -> None:
    path = tmp_path / "contacts.csv"
    path.write_text(CONTACTS)
    parsed = read_export(path)
    assert parsed.spec.kind is ExportKind.CONTACTS
    assert len(parsed.rows) == 3
    assert parsed.rows[0][0] == date(2026, 11, 1)


def test_read_export_rejects_an_empty_file(tmp_path: Path) -> None:
    path = tmp_path / "empty.csv"
    path.write_text("")
    with pytest.raises(UnknownExportError):
        read_export(path)
