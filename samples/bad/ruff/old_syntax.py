from typing import Generic, TypeAlias, TypeVar

T = TypeVar("T")
Row: TypeAlias = int


class Box(Generic[T]):
    pass
