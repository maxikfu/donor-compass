from partial_branch import clamp


def test_only_negative_input() -> None:
    assert clamp(-1) == 0
