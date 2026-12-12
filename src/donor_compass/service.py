import csv
import json
import shutil
from datetime import date
from pathlib import Path

import duckdb

from donor_compass import store
from donor_compass.exports import UnknownExportError, detect
from donor_compass.model import Channel, Model, ModelError, parse_model
from donor_compass.ranking import Action, calculation, rank
from donor_compass.store import Row
from donor_compass.workspace import Workspace

ACTION_FIELDS = (
    "constituent_type",
    "owner",
    "zip",
    "zip_town",
    "lifetime_giving_since_2024",
    "largest_gift",
    "last_gift_date",
    "last_gift_amount",
    "gift_count",
    "days_since_contact",
    "has_phone",
    "has_email",
    "local_need_line",
)

DETAIL_FIELDS = (
    "constituent_type",
    "zip",
    "assigned_to",
    "first_gift_date",
    "last_gift_date",
    "last_gift_amount",
    "lifetime_giving",
    "largest_gift",
    "gift_count",
    "gave_fy25",
    "gave_fy26",
    "gave_fy27",
    "monthly_status",
    "monthly_amount",
    "giving_society",
    "volunteer_hours",
    "events_count",
    "days_since_contact",
    "has_email",
    "has_phone",
    "promise_open",
    "tour_requested_unmet",
    "zip_town",
    "zip_in_service_area",
    "zip_food_insecurity_pct",
    "zip_capacity_index",
    "zip_need_index",
    "local_need_line",
)

RANKING_ROWS = """
SELECT constituents.*, donor_features.assigned_to AS owner,
    donor_features.days_since_contact, donor_features.zip_town,
    donor_features.local_need_line
FROM constituents JOIN donor_features USING (constituent_id)
ORDER BY constituents.constituent_id
"""

REPORT_COLUMNS = (
    "list",
    "rank",
    "constituent_id",
    "channel",
    "who",
    "message_type",
    "group",
    "reason",
    "channel_note",
    "chance",
    "lifetime_giving_since_2024",
    "priority",
    "calculation",
    "largest_gift",
    "last_gift_date",
    "last_gift_amount",
    "gave_fy25",
    "gave_fy26",
    "gave_fy27_so_far",
    "has_phone",
    "has_email",
    "do_not_solicit",
    "outcome",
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


def load_model(workspace: Workspace) -> Model:
    try:
        text = workspace.model.read_text(encoding="utf-8")
    except FileNotFoundError as error:
        message = f"can't find the ranking settings file at {workspace.model}"
        raise ModelError(message) from error
    return parse_model(text)


def action_entry(action: Action, row: Row) -> Payload:
    return {
        "list": action.list.value,
        "rank": action.rank,
        "constituent_id": action.donor.constituent_id,
        "channel": action.channel.value,
        "who": action.who,
        "message_type": action.message_type,
        "group": action.group,
        "reason": action.reason,
        "channel_note": action.channel_note,
        "chance": action.chance,
        "priority": None if action.priority is None else round(action.priority),
        "calculation": calculation(action),
        "facts": pick(row, ACTION_FIELDS),
    }


def yes_no(value: object) -> str:
    return {True: "yes", False: "no"}.get(value, "") if isinstance(value, bool) else ""


def report_line(action: Action) -> list[str]:
    donor = action.donor
    return [
        action.list.value,
        str(action.rank),
        donor.constituent_id,
        action.channel.value,
        action.who,
        action.message_type,
        action.group,
        action.reason,
        action.channel_note,
        "" if action.chance is None else str(action.chance),
        str(round(donor.lifetime)),
        "" if action.priority is None else str(round(action.priority)),
        calculation(action) or "",
        str(round(donor.largest)),
        "" if donor.last_gift_date is None else donor.last_gift_date.isoformat(),
        str(round(donor.last_gift_amount)),
        yes_no(donor.gave_fy25),
        yes_no(donor.gave_fy26),
        yes_no(donor.gave_fy27),
        yes_no(donor.has_phone),
        yes_no(donor.has_email),
        yes_no(donor.do_not_solicit),
        "",
    ]


def write_report(workspace: Workspace, actions: list[Action], as_of: object) -> str:
    workspace.prepare()
    target = workspace.reports / f"call-list-{as_of}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        lines: list[list[str]] = [report_line(action) for action in actions]
        writer.writerow(REPORT_COLUMNS)
        writer.writerows(lines)
    return target.name


def tally(actions: list[Action]) -> Payload:
    counts: Payload = {"total": len(actions)}
    for channel in Channel:
        counts[channel.value] = sum(1 for a in actions if a.channel is channel)
    return counts


def call_list(workspace: Workspace, limit: int) -> Payload:
    connection = open_database(workspace)
    try:
        current = status(connection)
        model = load_model(workspace)
        rows = store.fetch(connection, RANKING_ROWS)
    finally:
        connection.close()
    asks, thanks = rank(rows, model)
    by_id = {str(row["constituent_id"]): row for row in rows}
    return {
        "status": current,
        "report": write_report(workspace, asks + thanks, current["data_as_of"]),
        "summary": {"ask": tally(asks), "thank": tally(thanks)},
        "ask": [action_entry(a, by_id[a.donor.constituent_id]) for a in asks[:limit]],
        "thank": [
            action_entry(a, by_id[a.donor.constituent_id]) for a in thanks[:limit]
        ],
    }


def call_list_payload(workspace: Workspace, limit: int = 100) -> Payload:
    try:
        return call_list(workspace, limit)
    except (ModelError, NoDataError) as error:
        return problem_payload(error)


def problem_payload(error: Exception) -> Payload:
    if isinstance(error, ModelError):
        return {
            "error": "ranking settings have problems",
            "problems": str(error).splitlines(),
        }
    return {"error": str(error)}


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
