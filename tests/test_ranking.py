from datetime import date
from pathlib import Path

from donor_compass.model import Channel, Model, Pattern, parse_model
from donor_compass.ranking import Action, ListName, calculation, rank
from donor_compass.store import Row

MODEL = parse_model(
    (Path(__file__).parents[1] / "config" / "model_config.json").read_text()
)

TIGHT = Model(
    min_lifetime=2500,
    min_largest=1000,
    patterns={
        (True, True): Pattern("Loyal, missing this year", 0.69, "ASK"),
        (True, False): Pattern("Lapsed a year", 0.15, "WIN_BACK"),
    },
    call_up_to_rank=1,
    note_up_to_rank=2,
    thank_call_gift=5000,
    thank_call_lifetime=10000,
    thank_note_gift=1000,
    who={Channel.CALL: "CEO", Channel.NOTE: "CEO (signed)", Channel.EMAIL: "Staff"},
)


def donor(constituent_id: str, **fields: object) -> Row:
    row: Row = {
        "constituent_id": constituent_id,
        "lifetime_giving_since_2024": 3000.0,
        "largest_gift": 500.0,
        "last_gift_date": date(2025, 12, 1),
        "last_gift_amount": 500.0,
        "gave_fy25": True,
        "gave_fy26": True,
        "gave_fy27_so_far": False,
        "has_phone": True,
        "has_email": True,
        "do_not_solicit": False,
    }
    for name, value in fields.items():
        assert value is None or isinstance(value, (str, int, float, bool, date))
        row[name] = value
    return row


def ids(actions: list[Action]) -> list[str]:
    return [action.donor.constituent_id for action in actions]


def test_pool_needs_lifetime_or_a_large_gift() -> None:
    asks, thanks = rank(
        [
            donor("big_lifetime"),
            donor("big_gift", lifetime_giving_since_2024=100.0, largest_gift=1000.0),
            donor("small", lifetime_giving_since_2024=2499.0, largest_gift=999.0),
            donor("blank", lifetime_giving_since_2024=None, largest_gift=None),
        ],
        MODEL,
    )
    assert sorted(ids(asks)) == ["big_gift", "big_lifetime"]
    assert thanks == []


def test_who_is_asked_and_who_is_thanked() -> None:
    asks, thanks = rank(
        [
            donor("loyal"),
            donor("gave_this_year", gave_fy27_so_far=True, do_not_solicit=True),
            donor("do_not_ask", do_not_solicit=True),
            donor("old_only", gave_fy25=False, gave_fy26=False),
            donor("unknown_history", gave_fy25=None),
            donor("no_pattern_in_model", gave_fy25=False),
        ],
        TIGHT,
    )
    assert ids(asks) == ["loyal"]
    assert ids(thanks) == ["gave_this_year"]
    assert thanks[0].message_type == "THANK_YOU"
    assert thanks[0].reason == (
        "Gave this year; $3,000 since 2024; last gave $500 on 2025-12-01"
    )


def test_ask_order_and_channel_by_rank() -> None:
    asks, _ = rank(
        [
            donor("lapsed", gave_fy26=False, lifetime_giving_since_2024=10000.0),
            donor("loyal_small"),
            donor("loyal_big", lifetime_giving_since_2024=9000.0),
        ],
        TIGHT,
    )
    assert ids(asks) == ["loyal_big", "loyal_small", "lapsed"]
    assert [a.channel for a in asks] == [Channel.CALL, Channel.NOTE, Channel.EMAIL]
    assert [a.who for a in asks] == ["CEO", "CEO (signed)", "Staff"]
    assert asks[0].channel_note == "rank 1 (top 1)"
    assert asks[2].channel_note == "rank 3"
    assert asks[2].message_type == "WIN_BACK"
    assert calculation(asks[0]) == "0.69 x $9,000 = $6,210"
    assert asks[0].reason == (
        "Loyal, missing this year; $9,000 since 2024; largest gift $500; "
        "last gave $500 on 2025-12-01"
    )


def test_unreachable_channels_fall_back_to_a_note() -> None:
    asks, _ = rank(
        [
            donor("no_phone", has_phone=False, lifetime_giving_since_2024=9000.0),
            donor("second"),
            donor("no_email", has_email=None, lifetime_giving_since_2024=2600.0),
        ],
        TIGHT,
    )
    assert [a.channel for a in asks] == [Channel.NOTE, Channel.NOTE, Channel.NOTE]
    assert asks[0].channel_note.endswith(
        "no phone on file, so a note instead of a call"
    )
    assert asks[2].channel_note.endswith(
        "no email on file, so a note instead of an email"
    )


def test_thank_channel_by_gift_and_order() -> None:
    _, thanks = rank(
        [
            donor("small", gave_fy27_so_far=True, last_gift_amount=200.0),
            donor("mid", gave_fy27_so_far=True, last_gift_amount=1500.0),
            donor("loyal", gave_fy27_so_far=True, lifetime_giving_since_2024=12000.0),
            donor("big", gave_fy27_so_far=True, last_gift_amount=6000.0),
        ],
        TIGHT,
    )
    assert ids(thanks) == ["big", "loyal", "mid", "small"]
    assert [t.channel for t in thanks] == [
        Channel.CALL,
        Channel.CALL,
        Channel.NOTE,
        Channel.EMAIL,
    ]
    assert [t.rank for t in thanks] == [1, 2, 3, 4]
    assert thanks[1].channel_note == "$12,000 given since 2024"
    assert all(t.list is ListName.THANK for t in thanks)
    assert calculation(thanks[0]) is None
