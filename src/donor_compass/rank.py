from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from donor_compass.rules import Action, Condition, Op, Rule, RuleSet
from donor_compass.store import Row, Scalar

ORDERING = {Op.GT, Op.GTE, Op.LT, Op.LTE}


@dataclass(frozen=True)
class Reason:
    rule_id: str
    text: str


@dataclass(frozen=True)
class Ranked:
    constituent_id: str
    rank: int
    score: int
    action: Action
    reasons: tuple[Reason, ...]
    row: Row


def ordered[T: (float, date)](op: Op, left: T, right: T) -> bool:
    match op:
        case Op.GT:
            return left > right
        case Op.GTE:
            return left >= right
        case Op.LT:
            return left < right
        case _:
            return left <= right


def is_number(value: Scalar | tuple[str, ...]) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def compare(op: Op, actual: Scalar, expected: Scalar | tuple[str, ...]) -> bool:
    if isinstance(actual, date) and isinstance(expected, date):
        return ordered(op, actual, expected)
    if (
        isinstance(actual, int | float)
        and isinstance(expected, int | float)
        and is_number(actual)
        and is_number(expected)
    ):
        return ordered(op, float(actual), float(expected))
    return False


def matches(condition: Condition, row: Row) -> bool:
    actual = row.get(condition.column)
    expected = condition.value
    if condition.op in {Op.IS_TRUE, Op.IS_FALSE}:
        return actual is (condition.op is Op.IS_TRUE)
    if actual is None:
        return False
    if condition.op is Op.IN:
        return isinstance(expected, tuple) and actual in expected
    if condition.op in ORDERING:
        return compare(condition.op, actual, expected)
    return {Op.NOT_NULL: True, Op.EQ: actual == expected}.get(
        condition.op, actual != expected
    )


def shown(value: Scalar) -> str:
    if value is None:
        return "unknown"
    if isinstance(value, float) and value.is_integer():
        return f"{int(value):,}"
    if isinstance(value, float):
        return f"{value:,.2f}"
    return str(value)


def explain(rule: Rule, row: Row) -> Reason:
    values = {name: shown(value) for name, value in row.items()}
    return Reason(rule.id, rule.reason.format_map(values))


def points_first(rule: Rule) -> int:
    return -rule.points


type Scored = tuple[Row, int, Action, tuple[Reason, ...]]


def priority(entry: Scored) -> tuple[int, str]:
    return -entry[1], str(entry[0]["constituent_id"])


def score_row(row: Row, rules: RuleSet) -> tuple[int, Action, tuple[Reason, ...]]:
    fired = sorted(
        (rule for rule in rules.rules if all(matches(c, row) for c in rule.when)),
        key=points_first,
    )
    action = fired[0].action if fired else Action.CALL
    return (
        sum(rule.points for rule in fired),
        action,
        tuple(explain(r, row) for r in fired),
    )


def rank(rows: Sequence[Row], rules: RuleSet) -> tuple[Ranked, ...]:
    eligible = [
        row
        for row in rows
        if not any(matches(condition, row) for condition in rules.exclude)
    ]
    scored: list[Scored] = []
    for row in eligible:
        score, action, reasons = score_row(row, rules)
        if score > 0:
            scored.append((row, score, action, reasons))
    positive = sorted(scored, key=priority)
    return tuple(
        Ranked(str(row["constituent_id"]), place, score, action, reasons, row)
        for place, (row, score, action, reasons) in enumerate(
            positive[: rules.limit], 1
        )
    )
