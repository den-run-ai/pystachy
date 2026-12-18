from typing import Generic, TypeVar

T = TypeVar("T")


class Q(Generic[T]):
    def __init__(self, x: T) -> None:
        self.x = x

    def __str__(self) -> str:
        return self.x.missing


class P:
    def __init__(self) -> None:
        self.n = 3

    def never(self, v):
        self.z: Q[int] = v


print(P().n)
