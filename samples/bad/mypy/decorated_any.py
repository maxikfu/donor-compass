from collections.abc import Callable


def logged(f: Callable[..., int]) -> Callable[..., int]:
    return f


@logged
def age(years: int) -> int:
    return years