from typing import Protocol


class P(Protocol):
    def same(self, other: object) -> bool: ...


class C:
    def __init__(self, v: int) -> None:
        self.v = v

    def same(self, other: object) -> bool:
        return isinstance(other, C) and other.v == self.v


# A protocol's parameter annotated object takes any value, as in CPython: its table's entry passes
# it as object storage to each implementation, whose parameter annotated object takes it unchanged
p: P = C(1)
print(p.same(C(1)), p.same(5))
