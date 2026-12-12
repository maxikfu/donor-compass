import pytest

pytest.importorskip("not_a_real_module")


def test_runs() -> None:
    assert True
