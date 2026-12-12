from decimal import Decimal

from donor_compass.store import to_scalar


def test_to_scalar_keeps_plain_values_and_stringifies_the_rest() -> None:
    assert to_scalar(3) == 3
    assert to_scalar(None) is None
    assert to_scalar(Decimal("1.50")) == "1.50"
