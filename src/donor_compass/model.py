import json
from dataclasses import dataclass
from enum import StrEnum
from typing import cast


class Channel(StrEnum):
    CALL = "CALL"
    NOTE = "NOTE"
    EMAIL = "EMAIL"


class ModelError(ValueError):
    pass


@dataclass(frozen=True)
class Pattern:
    group: str
    chance: float
    message_type: str


type PatternKey = tuple[bool, bool]


@dataclass(frozen=True)
class Model:
    min_lifetime: float
    min_largest: float
    patterns: dict[PatternKey, Pattern]
    call_up_to_rank: int
    note_up_to_rank: int
    thank_call_gift: float
    thank_call_lifetime: float
    thank_note_gift: float
    who: dict[Channel, str]


PATTERN_KEYS: dict[str, PatternKey] = {
    "yes,yes": (True, True),
    "no,yes": (False, True),
    "yes,no": (True, False),
}


class Reader:
    def __init__(self) -> None:
        self.problems: list[str] = []

    def section(self, data: dict[str, object], key: str) -> dict[str, object]:
        value = data.get(key)
        if isinstance(value, dict):
            return cast("dict[str, object]", value)
        self.problems.append(f"{key}: add this section")
        return {}

    def number(self, data: dict[str, object], path: str, key: str) -> float:
        value = data.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return float(value)
        self.problems.append(f"{path}.{key}: must be a number")
        return 0.0

    def whole(self, data: dict[str, object], path: str, key: str) -> int:
        value = data.get(key)
        if isinstance(value, int) and not isinstance(value, bool) and value > 0:
            return value
        self.problems.append(f"{path}.{key}: must be a whole number above 0")
        return 1

    def text(self, data: dict[str, object], path: str, key: str) -> str:
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            return value
        self.problems.append(f"{path}.{key}: must be some text")
        return ""

    def ranks(self, data: dict[str, object]) -> tuple[int, int]:
        path = "ask_channel_by_rank"
        before = len(self.problems)
        call = self.whole(data, path, "CALL_up_to_rank")
        note = self.whole(data, path, "NOTE_up_to_rank")
        if len(self.problems) == before and note < call:
            self.problems.append(
                f"{path}.NOTE_up_to_rank: must be at least CALL_up_to_rank"
            )
        return call, note

    def pattern(self, data: dict[str, object], key: str) -> Pattern:
        path = f"patterns.{key}"
        chance = self.number(data, path, "chance")
        if not 0 <= chance <= 1:
            self.problems.append(f"{path}.chance: must be between 0 and 1")
        return Pattern(
            group=self.text(data, path, "group"),
            chance=chance,
            message_type=self.text(data, path, "message_type"),
        )

    def patterns(self, data: dict[str, object]) -> dict[PatternKey, Pattern]:
        found: dict[PatternKey, Pattern] = {}
        for key, value in data.items():
            if key == "description":
                continue
            if key not in PATTERN_KEYS or not isinstance(value, dict):
                allowed = ", ".join(PATTERN_KEYS)
                self.problems.append(f"patterns.{key}: use one of {allowed}")
                continue
            found[PATTERN_KEYS[key]] = self.pattern(
                cast("dict[str, object]", value), key
            )
        if not found:
            self.problems.append("patterns: add at least one giving pattern")
        return found


def parse_model(json_text: str) -> Model:
    try:
        data = cast("object", json.loads(json_text))
    except ValueError as error:
        message = f"model_config.json is not valid JSON: {error}"
        raise ModelError(message) from error
    if not isinstance(data, dict):
        message = "model_config.json must be a JSON object"
        raise ModelError(message)
    root = cast("dict[str, object]", data)
    read = Reader()
    pool = read.section(root, "pool")
    ask = read.section(root, "ask_channel_by_rank")
    thank = read.section(root, "thank_channel_by_gift")
    who = read.section(root, "who")
    call_up_to_rank, note_up_to_rank = read.ranks(ask)
    model = Model(
        min_lifetime=read.number(pool, "pool", "min_lifetime_giving"),
        min_largest=read.number(pool, "pool", "min_largest_gift"),
        patterns=read.patterns(read.section(root, "patterns")),
        call_up_to_rank=call_up_to_rank,
        note_up_to_rank=note_up_to_rank,
        thank_call_gift=read.number(
            thank, "thank_channel_by_gift", "CALL_if_gift_at_least"
        ),
        thank_call_lifetime=read.number(
            thank, "thank_channel_by_gift", "CALL_if_lifetime_at_least"
        ),
        thank_note_gift=read.number(
            thank, "thank_channel_by_gift", "NOTE_if_gift_at_least"
        ),
        who={channel: read.text(who, "who", channel.value) for channel in Channel},
    )
    if read.problems:
        raise ModelError("\n".join(read.problems))
    return model
