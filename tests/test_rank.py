from datetime import date

from donor_compass.rank import compare, matches, ordered, rank, shown
from donor_compass.rules import Action, Condition, Op, Rule, RuleSet
from donor_compass.store import Row


def test_ordered() -> None:
    assert ordered(Op.GT, 2.0, 1.0)
    assert ordered(Op.GTE, 1.0, 1.0)
    assert ordered(Op.LT, date(2026, 1, 1), date(2026, 1, 2))
    assert ordered(Op.LTE, 1.0, 1.0)


def test_compare() -> None:
    assert compare(Op.GT, 5, 2.5)
    assert compare(Op.LT, date(2026, 1, 1), date(2026, 2, 1))
    assert not compare(Op.GT, "5", 2)
    assert not compare(Op.GT, actual=True, expected=0)


def test_matches_every_op() -> None:
    row: Row = {"flag": True, "n": 10, "s": "Active", "missing": None}
    assert matches(Condition("flag", Op.IS_TRUE, None), row)
    assert not matches(Condition("flag", Op.IS_FALSE, None), row)
    assert not matches(Condition("missing", Op.IS_TRUE, None), row)
    assert not matches(Condition("missing", Op.EQ, "x"), row)
    assert matches(Condition("n", Op.NOT_NULL, None), row)
    assert matches(Condition("s", Op.EQ, "Active"), row)
    assert matches(Condition("s", Op.NE, "Ended"), row)
    assert matches(Condition("s", Op.IN, ("Active", "x")), row)
    assert not matches(Condition("s", Op.IN, "Active"), row)
    assert matches(Condition("n", Op.GTE, 10), row)


def test_shown() -> None:
    assert shown(None) == "unknown"
    assert shown(2500.0) == "2,500"
    assert shown(12.5) == "12.50"
    assert shown(date(2026, 1, 2)) == "2026-01-02"


def test_rank_scores_excludes_sorts_and_limits() -> None:
    rows: list[Row] = [
        {"constituent_id": "C3", "promise": True, "big": True, "dns": False},
        {"constituent_id": "C2", "promise": True, "big": False, "dns": False},
        {"constituent_id": "C1", "promise": True, "big": False, "dns": False},
        {"constituent_id": "C9", "promise": True, "big": True, "dns": True},
        {"constituent_id": "C0", "promise": False, "big": False, "dns": False},
    ]
    rules = RuleSet(
        exclude=(Condition("dns", Op.IS_TRUE, None),),
        rules=(
            Rule(
                "promise",
                (Condition("promise", Op.IS_TRUE, None),),
                10,
                Action.CALL,
                "promised",
            ),
            Rule(
                "big",
                (Condition("big", Op.IS_TRUE, None),),
                20,
                Action.VISIT,
                "big donor {constituent_id}",
            ),
        ),
        limit=2,
    )
    ranked = rank(rows, rules)
    assert [entry.constituent_id for entry in ranked] == ["C3", "C1"]
    assert ranked[0].action is Action.VISIT
    assert ranked[0].score == 30
    assert [reason.text for reason in ranked[0].reasons] == ["big donor C3", "promised"]
    assert ranked[1].rank == 2
