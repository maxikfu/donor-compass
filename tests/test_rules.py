from datetime import date

import duckdb
import pytest

from donor_compass import store
from donor_compass.rules import (
    Action,
    Condition,
    Kind,
    Op,
    RulesError,
    kind_of,
    parse_rules,
)
from donor_compass.service import columns
from tests.sample_exports import RULES

COLUMNS = {
    "promise_open": Kind.FLAG,
    "lifetime_giving": Kind.NUMBER,
    "last_gift_date": Kind.DATE,
    "monthly_status": Kind.TEXT,
}

VALID = """
limit = 5
exclude = [{ col = "promise_open", op = "is_false" }]

[[rules]]
id = "big"
points = 10
action = "visit"
reason = "Gave {lifetime_giving}"
when = [
  { col = "lifetime_giving", op = "gte", value = 1000 },
  { col = "last_gift_date", op = "lt", value = 2026-01-01 },
  { col = "monthly_status", op = "in", value = ["Active", "Card failed"] },
]
"""


def errors_for(text: str) -> list[str]:
    with pytest.raises(RulesError) as caught:
        parse_rules(text, COLUMNS)
    return str(caught.value).splitlines()


def rule(when: str, extra: str = "") -> str:
    return (
        f'[[rules]]\nid = "r"\npoints = 1\naction = "call"\n'
        f'reason = "x"\nwhen = [{when}]\n{extra}'
    )


def test_kind_of() -> None:
    assert kind_of("BOOLEAN") is Kind.FLAG
    assert kind_of("DATE") is Kind.DATE
    assert kind_of("VARCHAR") is Kind.TEXT
    assert kind_of("BIGINT") is Kind.NUMBER


def test_parses_a_valid_file() -> None:
    parsed = parse_rules(VALID, COLUMNS)
    assert parsed.limit == 5
    assert parsed.exclude == (Condition("promise_open", Op.IS_FALSE, None),)
    (only,) = parsed.rules
    assert only.action is Action.VISIT
    assert only.when[1].value == date(2026, 1, 1)
    assert only.when[2].value == ("Active", "Card failed")


def test_the_shipped_rules_match_the_real_columns() -> None:
    connection = duckdb.connect()
    store.initialize(connection)
    parsed = parse_rules(RULES.read_text(), columns(connection))
    assert len(parsed.rules) >= 5


def test_invalid_toml() -> None:
    assert errors_for("limit = = 3")[0].startswith("ranking file is not valid TOML")


def test_needs_rules_and_a_good_limit() -> None:
    assert errors_for("limit = 0") == [
        "rules: add at least one [[rules]] entry",
        "limit: must be a whole number above 0",
    ]


def test_condition_problems() -> None:
    found = errors_for(
        rule(
            '"text", { col = "lifetime_givin", op = "gt", value = 1 }, '
            '{ col = "zzz", op = "eq" }, { col = "promise_open", op = "bogus" }, '
            '{ col = "promise_open", op = "gt", value = 1 }, '
            '{ col = "lifetime_giving", op = "gt", value = "lots" }, '
            '{ col = "monthly_status", op = "in", value = "Active" }, '
            '{ col = "last_gift_date", op = "gt", value = 3 }, '
            '{ col = "monthly_status", op = "eq", value = 3 }, '
            '{ col = "lifetime_giving", op = "gt", value = true }'
        )
    )
    assert found == [
        "r.when[0]: each condition needs col and op",
        "r.when[1]: unknown column 'lifetime_givin' (did you mean lifetime_giving?)",
        "r.when[2]: unknown column 'zzz'",
        "r.when[3]: unknown op 'bogus'",
        "r.when[4]: promise_open is a flag column; use one of: is_false, is_true",
        "r.when[5]: value for lifetime_giving gt must be a number",
        "r.when[6]: value for monthly_status in must be a text",
        "r.when[7]: value for last_gift_date gt must be a date",
        "r.when[8]: value for monthly_status eq must be a text",
        "r.when[9]: value for lifetime_giving gt must be a number",
    ]


def test_rule_problems() -> None:
    text = 'exclude = "nope"\nrules = ["nope"]\n[[more]]\nx = 1\n'
    assert errors_for(text) == [
        "exclude: must be a list of conditions",
        "rules[0]: must be a table",
    ]


def test_rule_field_problems() -> None:
    text = (
        '[[rules]]\nid = "bad"\npoints = "ten"\naction = "shout"\n'
        'reason = "Gave {lifetime_givng}"\nwhen = []\n'
    )
    assert errors_for(text) == [
        "bad: points must be a whole number",
        "bad: action must be one of: call, card, visit, email",
        "bad.reason: unknown column {lifetime_givng} (did you mean lifetime_giving?)",
    ]


def test_rules_must_be_a_list() -> None:
    assert errors_for('rules = "x"') == ["rules: add at least one [[rules]] entry"]
