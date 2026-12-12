import json
from typing import cast


def as_dict(value: object) -> dict[str, object]:
    assert isinstance(value, dict)
    return cast("dict[str, object]", value)


def as_list(value: object) -> list[object]:
    assert isinstance(value, list)
    return cast("list[object]", value)


def parse(text: str) -> dict[str, object]:
    return as_dict(cast("object", json.loads(text)))
