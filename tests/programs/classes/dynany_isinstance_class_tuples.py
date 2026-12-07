# pystachy: dynamic-any
# In a module that opts in to dynamic Any, isinstance(x, (A, B)) narrows x to the union A | B
# where a method that A and B define and their base does not needs it, as it does in a module
# that does not opt in, also where the narrowed block compares x with an Any value, stores it
# into a list of them or reads it back from one
from typing import Any


class Base:
    def __init__(self, n: int) -> None:
        self.n = n


class A(Base):
    def label(self) -> str:
        return "a" + str(self.n)


class B(Base):
    def label(self) -> str:
        return "b" + str(self.n)


def labels(xs: list[Base]) -> list[str]:
    out: list[str] = []
    for x in xs:
        if isinstance(x, (A, B)):
            out.append(x.label())
    return out


def find(xs: list[Base], target: Any) -> str:
    for x in xs:
        if isinstance(x, (A, B)) and x == target:
            return x.label()
    return "-"


def keep(xs: list[Base], box: list[Any]) -> int:
    n = 0
    for x in xs:
        if isinstance(x, (A, B)):
            box.append(x)
            n += len(x.label())
    return n


b = B(2)
xs: list[Base] = [A(1), b, Base(3), A(4)]
print(labels(xs))
print(find(xs, b), find(xs, B(2)), find(xs, "b2"), find(xs, 2))
box: list[Any] = ["start"]
print(keep(xs, box), [type(v).__name__ for v in box], box[2] is b)
got: Any = box[1]
print(got.label(), isinstance(got, (A, B)), isinstance(box[0], (A, B)))
