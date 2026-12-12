import csv
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from functools import partial
from pathlib import Path

type Cell = str | float | int | bool | date | None
type Parser = Callable[[str], Cell]


class ExportKind(StrEnum):
    CONSTITUENTS = "constituents"
    GIFTS = "gifts"
    CONTACTS = "contacts"
    APPEALS = "appeals"
    ZIP_CONTEXT = "zip_context"


class BadValueError(ValueError):
    pass


class MissingValueError(ValueError):
    pass


class UnknownExportError(ValueError):
    pass


def text(raw: str) -> str | None:
    return raw.strip() or None


def required_text(raw: str) -> str:
    value = raw.strip()
    if not value:
        raise MissingValueError
    return value


def flag(raw: str) -> bool | None:
    value = raw.strip().lower()
    if value in {"yes", "y", "true"}:
        return True
    if value in {"no", "n", "false"}:
        return False
    if not value:
        return None
    raise BadValueError


def number(raw: str) -> float | None:
    value = raw.strip().replace(",", "").removeprefix("$")
    if not value:
        return None
    try:
        return float(value)
    except ValueError as error:
        raise BadValueError from error


def whole(raw: str) -> int | None:
    value = number(raw)
    if value is None:
        return None
    if not value.is_integer():
        raise BadValueError
    return int(value)


def day(raw: str) -> date | None:
    value = raw.strip()
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise BadValueError from error


def required_day(raw: str) -> date:
    value = day(raw)
    if value is None:
        raise MissingValueError
    return value


@dataclass(frozen=True)
class ExportSpec:
    kind: ExportKind
    columns: tuple[tuple[str, Parser], ...]
    insert: str

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(name for name, _ in self.columns)


CONSTITUENTS = ExportSpec(
    ExportKind.CONSTITUENTS,
    (
        ("constituent_id", required_text),
        ("constituent_type", text),
        ("zip", text),
        ("has_email", flag),
        ("has_phone", flag),
        ("do_not_solicit", flag),
        ("assigned_to", text),
        ("first_gift_date", day),
        ("first_gift_channel", text),
        ("last_gift_date", day),
        ("last_gift_amount", number),
        ("gift_count", whole),
        ("lifetime_giving_since_2024", number),
        ("largest_gift", number),
        ("gave_fy25", flag),
        ("gave_fy26", flag),
        ("gave_fy27_so_far", flag),
        ("monthly_status", text),
        ("monthly_amount", number),
        ("giving_society_fy26", text),
        ("volunteer_hours_last_12_mo", number),
        ("events_attended", text),
    ),
    "INSERT OR REPLACE INTO constituents VALUES "
    "(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
)

GIFTS = ExportSpec(
    ExportKind.GIFTS,
    (
        ("gift_id", required_text),
        ("constituent_id", required_text),
        ("gift_date", required_day),
        ("amount", number),
        ("payment_method", text),
        ("appeal_code", text),
        ("fund", text),
        ("gift_type", text),
        ("acknowledged", flag),
        ("acknowledged_on", day),
    ),
    "INSERT OR REPLACE INTO gifts VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
)

CONTACTS = ExportSpec(
    ExportKind.CONTACTS,
    (
        ("date", required_day),
        ("constituent_id", required_text),
        ("staff_role", required_text),
        ("contact_type", required_text),
        ("outcome", required_text),
    ),
    "INSERT OR REPLACE INTO contacts VALUES (?, ?, ?, ?, ?)",
)

APPEALS = ExportSpec(
    ExportKind.APPEALS,
    (
        ("appeal_code", required_text),
        ("appeal_name", text),
        ("channel", text),
        ("starts", day),
        ("fiscal_year", text),
    ),
    "INSERT OR REPLACE INTO appeals VALUES (?, ?, ?, ?, ?)",
)

ZIP_CONTEXT = ExportSpec(
    ExportKind.ZIP_CONTEXT,
    (
        ("zip", required_text),
        ("town", text),
        ("in_service_area", flag),
        ("donor_count", whole),
        ("population", whole),
        ("median_household_income", number),
        ("median_home_value", number),
        ("pct_households_200k_plus", number),
        ("poverty_pct", number),
        ("irs_avg_agi", number),
        ("irs_pct_returns_200k_plus", number),
        ("irs_pct_returns_itemizing_charity", number),
        ("irs_avg_charitable_deduction", number),
        ("food_insecurity_pct", number),
        ("snap_pct", number),
        ("housing_insecurity_pct", number),
        ("utility_shutoff_threat_pct", number),
        ("lack_transportation_pct", number),
        ("social_isolation_pct", number),
        ("capacity_index", number),
        ("need_index", number),
        ("local_need_line", text),
        ("sources", text),
    ),
    "INSERT OR REPLACE INTO zip_context VALUES ("
    "?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
)

SPECS = (CONSTITUENTS, GIFTS, CONTACTS, APPEALS, ZIP_CONTEXT)


MISSING_SHOWN = 5


def overlap(spec: ExportSpec, present: set[str]) -> int:
    return len(set(spec.names) & present)


def detect(header: Sequence[str]) -> ExportSpec:
    present = {name.strip() for name in header}
    ranked = sorted(SPECS, key=partial(overlap, present=present), reverse=True)
    complete = [spec for spec in ranked if set(spec.names) <= present]
    if complete:
        return complete[0]
    closest = ranked[0]
    missing = [name for name in closest.names if name not in present]
    shown = ", ".join(missing[:MISSING_SHOWN])
    extra = len(missing) - MISSING_SHOWN
    more = f" and {extra} more" if extra > 0 else ""
    message = (
        "The column headers don't match any known export. "
        f"Closest is {closest.kind.value}, which is missing: {shown}{more}"
    )
    raise UnknownExportError(message)


@dataclass(frozen=True)
class ParsedExport:
    spec: ExportSpec
    rows: tuple[tuple[Cell, ...], ...]
    problems: tuple[str, ...]


def problem_text(line: int, column: str, error: ValueError) -> str:
    if isinstance(error, MissingValueError):
        return f"row {line}: {column} is empty but required"
    return f"row {line}: {column} is not a valid value"


def parse_record(
    spec: ExportSpec, record: dict[str, str], line: int
) -> tuple[tuple[Cell, ...] | None, list[str]]:
    cells: list[Cell] = []
    problems: list[str] = []
    for name, parse in spec.columns:
        try:
            cells.append(parse(record.get(name, "")))
        except ValueError as error:
            problems.append(problem_text(line, name, error))
    return (None if problems else tuple(cells)), problems


def read_export(path: Path) -> ParsedExport:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        lines = list(csv.reader(handle))
    header = [name.strip() for name in lines[0]] if lines else []
    spec = detect(header)
    rows: list[tuple[Cell, ...]] = []
    problems: list[str] = []
    for line, values in enumerate(lines[1:], start=2):
        if not any(value.strip() for value in values):
            continue
        cells, found = parse_record(spec, dict(zip(header, values, strict=False)), line)
        problems.extend(found)
        if cells is not None:
            rows.append(cells)
    return ParsedExport(spec, tuple(rows), tuple(problems))
