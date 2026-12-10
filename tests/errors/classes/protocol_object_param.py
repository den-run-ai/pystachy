# error: P.same(): its parameter 'other' has no fixed type (annotated object, Any or a TypeVar of the method alone), which a call through a stored interface needs: annotate it with a type or a union of types
from typing import Protocol


class P(Protocol):
    def same(self, other: object) -> bool: ...


class C:
    def __init__(self, v: int) -> None:
        self.v = v

    def same(self, other: object) -> bool:
        return isinstance(other, C) and other.v == self.v


# CPython: True False. A parameter annotated object takes each call's own argument type, where
# a protocol's table entry takes one type for every implementation
p: P = C(1)
print(p.same(C(1)), p.same(5))
