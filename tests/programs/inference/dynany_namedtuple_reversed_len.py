# pystachy: dynamic-any
# reversed() of a NamedTuple held in Any whose class defines __len__ but not __reversed__:
# CPython's sequence protocol, as tuple has no __reversed__. It takes that __len__ once (a
# negative one raises ValueError) and reads the fields from n - 1 down; past the fields, the
# first IndexError ends it with none (#1931: it raised TypeError, not reversible)
from typing import Any, NamedTuple


class Row(NamedTuple):
    x: int
    y: str
    z: float

    def __len__(self) -> int:
        return self.x


class Bad(NamedTuple):
    a: int
    b: int

    def __len__(self) -> int:
        return -1


class Plain(NamedTuple):
    a: int
    b: int


def rev(v: Any) -> None:
    try:
        r = reversed(v)
        print(type(r).__name__, list(r))
    except ValueError as e:
        print("ValueError", e)


for k in [0, 1, 2, 3, 4]:
    rev(Row(k, "s", 1.5))
rev(Bad(1, 2))
rev(Plain(1, 2))
rev((1, 2))
rev([3, 4])
v: Any = Row(2, "t", 2.5)
for item in reversed(v):
    print("item", item)
print(len(v), list(v), v[2], [*reversed(Plain(5, 6))])
