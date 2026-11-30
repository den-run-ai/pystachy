# pystachy: dynamic-any
# A NamedTuple class's own __add__ receives another NamedTuple held in Any as itself, and a
# NamedTuple without one concatenates as tuple's + does, the other's fields included.
from typing import Any, NamedTuple


class Add(NamedTuple):
    v: int

    def __add__(self, other: Any) -> Any:
        return self.v + other.x


class Pt(NamedTuple):
    x: int


a: Any = Add(1)
p: Any = Pt(4)
print(a + p)
print(p + a)
print(p + p, p * 2, 2 * p)
