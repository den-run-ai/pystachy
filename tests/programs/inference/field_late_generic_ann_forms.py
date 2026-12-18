from typing import Generic, Optional, TypeVar

T = TypeVar("T")


class Q(Generic[T]):
    def __init__(self, x: T) -> None:
        self.x = x

    def __str__(self) -> str:
        return self.x.missing


class P:
    def __init__(self) -> None:
        self.n = 3

    def quoted(self, v):
        self.a: "Q[int]" = v

    def nested(self, v):
        self.b: list[Q[int]] = v

    def optional(self, v):
        self.c: Optional[Q[int]] = v

    def aliased(self, v):
        self.d: A = v


A = Q[int]
print(P().n, hasattr(P(), "a"), hasattr(P(), "d"))
