from typing import Generic, Protocol, TypeVar

T = TypeVar("T")


class Q(Generic[T]):
    def __init__(self, x: T) -> None:
        self.x = x


class I(Protocol[T]):
    def get(self) -> Q[T]: ...


class P:
    def __init__(self) -> None:
        self.n = 3

    def never(self, v):
        self.z: I[int] = v


print(P().n)
