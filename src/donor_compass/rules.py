import difflib
import string
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import cast


class Kind(StrEnum):
    FLAG = "flag"
    NUMBER = "number"
    TEXT = "text"
    DATE = "date"


class Op(StrEnum):
    EQ = "eq"
    NE = "ne"
    GT = "gt"
    GTE = "gte"
    LT = "lt"
    LTE = "lte"
    IN = "in"
    IS_TRUE = "is_true"
    IS_FALSE = "is_false"
    NOT_NULL = "not_null"


class Action(StrEnum):
    CALL = "call"
    CARD = "card"
    VISIT = "visit"
    EMAIL = "email"


type Value = str | int | float | bool | date | tuple[str, ...] | None

ORDERED = {Op.EQ, Op.NE, Op.GT, Op.GTE, Op.LT, Op.LTE, Op.NOT_NULL}
ALLOWED: dict[Kind, set[Op]] = {
    Kind.FLAG: {Op.IS_TRUE, Op.IS_FALSE},
    Kind.NUMBER: ORDERED,
    Kind.DATE: ORDERED,
    Kind.TEXT: {Op.EQ, Op.NE, Op.IN, Op.NOT_NULL},
}
NO_VALUE = {Op.IS_TRUE, Op.IS_FALSE, Op.NOT_NULL}


@dataclass(frozen=True)
class Condition:
    column: str
    op: Op
    value: Value


@dataclass(frozen=True)
class Rule:
    id: str
    when: tuple[Condition, ...]
    points: int
    action: Action
    reason: str


@dataclass(frozen=True)
class RuleSet:
    exclude: tuple[Condition, ...]
    rules: tuple[Rule, ...]
    limit: int


class RulesError(ValueError):
    pass


def kind_of(database_type: str) -> Kind:
    if database_type == "BOOLEAN":
        return Kind.FLAG
    if database_type == "DATE":
        return Kind.DATE
    if database_type == "VARCHAR":
        return Kind.TEXT
    return Kind.NUMBER


def suggestion(name: str, columns: Mapping[str, Kind]) -> str:
    close = difflib.get_close_matches(name, list(columns), n=1)
    return f" (did you mean {close[0]}?)" if close else ""


def value_fits(kind: Kind, op: Op, value: object) -> bool:
    if op is Op.IN:
        return isinstance(value, list) and all(isinstance(item, str) for item in value)
    if kind is Kind.NUMBER:
        return isinstance(value, int | float) and not isinstance(value, bool)
    if kind is Kind.DATE:
        return isinstance(value, date)
    return isinstance(value, str)


def to_value(op: Op, raw: object) -> Value:
    if op in NO_VALUE:
        return None
    if isinstance(raw, list):
        return tuple(str(item) for item in cast("list[object]", raw))
    return cast("Value", raw)


def parse_condition(
    where: str, raw: object, columns: Mapping[str, Kind], errors: list[str]
) -> Condition | None:
    if not isinstance(raw, dict):
        errors.append(f"{where}: each condition needs col and op")
        return None
    entry = cast("dict[str, object]", raw)
    column = str(entry.get("col", ""))
    if column not in columns:
        errors.append(
            f"{where}: unknown column {column!r}{suggestion(column, columns)}"
        )
        return None
    kind = columns[column]
    try:
        op = Op(str(entry.get("op", "")))
    except ValueError:
        errors.append(f"{where}: unknown op {entry.get('op')!r}")
        return None
    if op not in ALLOWED[kind]:
        allowed = ", ".join(sorted(ALLOWED[kind]))
        errors.append(f"{where}: {column} is a {kind} column; use one of: {allowed}")
        return None
    raw_value = entry.get("value")
    if op not in NO_VALUE and not value_fits(kind, op, raw_value):
        errors.append(f"{where}: value for {column} {op} must be a {kind}")
        return None
    return Condition(column, op, to_value(op, raw_value))


def parse_conditions(
    where: str, raw: object, columns: Mapping[str, Kind], errors: list[str]
) -> tuple[Condition, ...]:
    if not isinstance(raw, list):
        errors.append(f"{where}: must be a list of conditions")
        return ()
    found = [
        parse_condition(f"{where}[{index}]", item, columns, errors)
        for index, item in enumerate(cast("list[object]", raw))
    ]
    return tuple(condition for condition in found if condition is not None)


def placeholders(template: str) -> list[str]:
    return [field for _, field, _, _ in string.Formatter().parse(template) if field]


def parse_rule(
    index: int, raw: object, columns: Mapping[str, Kind], errors: list[str]
) -> Rule | None:
    if not isinstance(raw, dict):
        errors.append(f"rules[{index}]: must be a table")
        return None
    entry = cast("dict[str, object]", raw)
    rule_id = str(entry.get("id", f"rules[{index}]"))
    before = len(errors)
    when = parse_conditions(f"{rule_id}.when", entry.get("when"), columns, errors)
    points = entry.get("points")
    if not isinstance(points, int) or isinstance(points, bool):
        errors.append(f"{rule_id}: points must be a whole number")
    try:
        action = Action(str(entry.get("action", "")))
    except ValueError:
        errors.append(f"{rule_id}: action must be one of: {', '.join(Action)}")
        action = Action.CALL
    reason = str(entry.get("reason", ""))
    errors.extend(
        f"{rule_id}.reason: unknown column {{{field}}}{suggestion(field, columns)}"
        for field in placeholders(reason)
        if field not in columns
    )
    if len(errors) > before or not isinstance(points, int):
        return None
    return Rule(rule_id, when, points, action, reason)


def parse_rules(text: str, columns: Mapping[str, Kind]) -> RuleSet:
    try:
        document = cast("dict[str, object]", tomllib.loads(text))
    except ValueError as error:
        message = f"ranking file is not valid TOML: {error}"
        raise RulesError(message) from error
    errors: list[str] = []
    exclude = parse_conditions("exclude", document.get("exclude", []), columns, errors)
    raw_rules = document.get("rules", [])
    entries = cast("list[object]", raw_rules) if isinstance(raw_rules, list) else []
    if not entries:
        errors.append("rules: add at least one [[rules]] entry")
    found = [
        parse_rule(index, raw, columns, errors) for index, raw in enumerate(entries)
    ]
    limit = document.get("limit", 25)
    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
        errors.append("limit: must be a whole number above 0")
        limit = 25
    if errors:
        raise RulesError("\n".join(errors))
    return RuleSet(exclude, tuple(rule for rule in found if rule is not None), limit)
