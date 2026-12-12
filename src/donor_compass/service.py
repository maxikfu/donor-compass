import csv
import json
import shutil
from collections import Counter
from datetime import date
from pathlib import Path

import duckdb

from donor_compass import store
from donor_compass.exports import UnknownExportError, detect
from donor_compass.rank import Ranked, rank
from donor_compass.rules import Kind, RulesError, RuleSet, kind_of, parse_rules
from donor_compass.store import Row
from donor_compass.workspace import Workspace

LIST_FIELDS = (
    "constituent_type",
    "zip",
    "assigned_to",
    "last_gift_date",
    "last_gift_amount",
    "lifetime_giving",
    "gift_count",
    "monthly_status",
    "days_since_contact",
)

DETAIL_FIELDS = (
    *LIST_FIELDS,
    "has_email",
    "has_phone",
    "first_gift_date",
    "largest_gift",
    "gave_fy25",
    "gave_fy26",
    "gave_fy27",
    "monthly_amount",
    "giving_society",
    "volunteer_hours",
    "events_count",
    "promise_open",
    "tour_requested_unmet",
    "zip_median_income",
    "zip_pct_bachelors",
    "zip_median_home_value",
)

RECENT_GIFTS = """
SELECT gifts.gift_date, gifts.amount, coalesce(appeals.appeal_name, gifts.appeal_code)
    AS appeal, gifts.fund, gifts.payment_method
FROM gifts LEFT JOIN appeals ON appeals.appeal_code = gifts.appeal_code
WHERE gifts.constituent_id = ?
ORDER BY gifts.gift_date DESC
LIMIT 10
"""

RECENT_CONTACTS = """
SELECT date, staff_role, contact_type, outcome
FROM contacts WHERE constituent_id = ? ORDER BY date DESC LIMIT 10
"""

type Payload = dict[str, object]


def recognized(path: Path) -> bool:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        header = next(csv.reader(handle), [])
    try:
        detect(header)
    except UnknownExportError:
        return False
    return True


def stage(workspace: Workspace, source: Path) -> list[str]:
    workspace.prepare()
    copied = [path for path in sorted(source.glob("*.csv")) if recognized(path)]
    for path in copied:
        shutil.copy2(path, workspace.inbox / path.name)
    return [path.name for path in copied]


def columns(connection: duckdb.DuckDBPyConnection) -> dict[str, Kind]:
    types = store.column_types(connection, "donor_features")
    return {name: kind_of(kind) for name, kind in types.items()}


def load_rules(connection: duckdb.DuckDBPyConnection, path: Path) -> RuleSet:
    return parse_rules(path.read_text(encoding="utf-8"), columns(connection))


def pick(row: Row, fields: tuple[str, ...]) -> Payload:
    return {field: row.get(field) for field in fields}


class NoDataError(RuntimeError):
    pass


NO_DATA = (
    "No donor data is loaded yet. Whoever runs Donor Compass should run "
    "`python -m donor_compass load` on the Raiser's Edge exports."
)


def open_database(workspace: Workspace) -> duckdb.DuckDBPyConnection:
    if not workspace.database.exists():
        raise NoDataError(NO_DATA)
    return store.connect(workspace.database, read_only=True)


def status(connection: duckdb.DuckDBPyConnection) -> Payload:
    summary: Payload = {}
    summary.update(
        store.fetch(
            connection,
            "SELECT count(*) AS donors, any_value(as_of) AS data_as_of "
            "FROM donor_features",
        )[0]
    )
    return summary


def ranked_entry(entry: Ranked) -> Payload:
    return {
        "rank": entry.rank,
        "constituent_id": entry.constituent_id,
        "action": entry.action.value,
        "score": entry.score,
        "reasons": [reason.text for reason in entry.reasons],
        "reason_ids": [reason.rule_id for reason in entry.reasons],
        "facts": pick(entry.row, LIST_FIELDS),
    }


def write_report(
    workspace: Workspace, ranked: tuple[Ranked, ...], as_of: object
) -> Path:
    target = workspace.reports / f"call-list-{as_of}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        header: list[str] = [
            "rank",
            "constituent_id",
            "action",
            "score",
            "reasons",
            "outcome",
        ]
        lines: list[list[str]] = [
            [
                str(entry.rank),
                entry.constituent_id,
                entry.action.value,
                str(entry.score),
                "; ".join(reason.text for reason in entry.reasons),
                "",
            ]
            for entry in ranked
        ]
        writer.writerow(header)
        writer.writerows(lines)
    return target


def ranked_list(workspace: Workspace) -> tuple[Payload, tuple[Ranked, ...]]:
    connection = open_database(workspace)
    try:
        current = status(connection)
        rules = load_rules(connection, workspace.rules)
        rows = store.fetch(connection, "SELECT * FROM donor_features")
    finally:
        connection.close()
    ranked = rank(rows, rules)
    write_report(workspace, ranked, current["data_as_of"])
    return current, ranked


def problem_payload(error: Exception) -> Payload:
    if isinstance(error, RulesError):
        return {
            "error": "ranking rules have problems",
            "problems": str(error).splitlines(),
        }
    return {"error": str(error)}


def ranked_payload(workspace: Workspace, limit: int | None = None) -> Payload:
    try:
        current, ranked = ranked_list(workspace)
    except (RulesError, NoDataError) as error:
        return problem_payload(error)
    shown = ranked[:limit] if limit else ranked
    return {
        "status": current,
        "report": f"call-list-{current['data_as_of']}.csv",
        "donors": [ranked_entry(entry) for entry in shown],
    }


def tally(values: list[str]) -> list[Payload]:
    counts = Counter(values)
    return [{"label": label, "count": count} for label, count in counts.most_common()]


def dashboard_payload(workspace: Workspace, limit: int) -> Payload:
    try:
        current, ranked = ranked_list(workspace)
    except (RulesError, NoDataError) as error:
        return problem_payload(error)
    shown = ranked[:limit]
    return {
        "status": current,
        "report": f"call-list-{current['data_as_of']}.csv",
        "by_action": tally([entry.action.value for entry in shown]),
        "by_reason": tally(
            [reason.rule_id for entry in shown for reason in entry.reasons]
        ),
        "donors": [ranked_entry(entry) for entry in shown],
    }


def donor_payload(workspace: Workspace, constituent_id: str) -> Payload:
    try:
        connection = open_database(workspace)
    except NoDataError as error:
        return problem_payload(error)
    try:
        current = status(connection)
        found = store.fetch(
            connection,
            "SELECT * FROM donor_features WHERE constituent_id = ?",
            [constituent_id],
        )
        if not found:
            return {"status": current, "error": f"no donor with ID {constituent_id}"}
        gifts = store.fetch(connection, RECENT_GIFTS, [constituent_id])
        contacts = store.fetch(connection, RECENT_CONTACTS, [constituent_id])
    finally:
        connection.close()
    return {
        "status": current,
        "constituent_id": constituent_id,
        "facts": pick(found[0], DETAIL_FIELDS),
        "recent_gifts": gifts,
        "recent_contacts": contacts,
    }


def encode(value: object) -> str:
    return value.isoformat() if isinstance(value, date) else str(value)


def to_json(payload: Payload) -> str:
    return json.dumps(payload, default=encode, indent=2)
