import json
from pathlib import Path
from typing import cast

import pytest

from donor_compass.model import Channel, ModelError, parse_model
from tests.json_view import as_dict

SHIPPED = (Path(__file__).parents[1] / "config" / "model_config.json").read_text()


def edited(**changes: object) -> str:
    data = as_dict(cast("object", json.loads(SHIPPED)))
    data.update(changes)
    return json.dumps(data)


def problems(text: str) -> list[str]:
    with pytest.raises(ModelError) as raised:
        parse_model(text)
    return str(raised.value).splitlines()


def test_shipped_model_reads() -> None:
    model = parse_model(SHIPPED)
    assert model.min_lifetime == 2500
    assert model.patterns[True, True].chance == 0.69
    assert model.call_up_to_rank == 10
    assert model.who[Channel.EMAIL].startswith("Development staff")


def test_not_json_or_not_an_object() -> None:
    assert problems("{")[0].startswith("model_config.json is not valid JSON")
    assert problems("[]") == ["model_config.json must be a JSON object"]


def test_every_problem_is_named() -> None:
    found = problems(
        edited(
            pool={"min_lifetime_giving": "lots", "min_largest_gift": True},
            patterns={"description": "x", "maybe,yes": {}, "yes,yes": {"chance": 2}},
            ask_channel_by_rank={"CALL_up_to_rank": 10, "NOTE_up_to_rank": 0},
            who={"CALL": "CEO", "NOTE": " "},
        )
    )
    assert found == [
        "ask_channel_by_rank.NOTE_up_to_rank: must be a whole number above 0",
        "pool.min_lifetime_giving: must be a number",
        "pool.min_largest_gift: must be a number",
        "patterns.maybe,yes: use one of yes,yes, no,yes, yes,no",
        "patterns.yes,yes.chance: must be between 0 and 1",
        "patterns.yes,yes.group: must be some text",
        "patterns.yes,yes.message_type: must be some text",
        "who.NOTE: must be some text",
        "who.EMAIL: must be some text",
    ]


def test_missing_sections_and_rank_order() -> None:
    assert problems(edited(patterns={"description": "none"}, who=None)) == [
        "who: add this section",
        "patterns: add at least one giving pattern",
        "who.CALL: must be some text",
        "who.NOTE: must be some text",
        "who.EMAIL: must be some text",
    ]
    assert problems(
        edited(ask_channel_by_rank={"CALL_up_to_rank": 10, "NOTE_up_to_rank": 5})
    ) == ["ask_channel_by_rank.NOTE_up_to_rank: must be at least CALL_up_to_rank"]
