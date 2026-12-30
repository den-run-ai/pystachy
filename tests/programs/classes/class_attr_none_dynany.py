# pystachy: dynamic-any
# A class attribute bound to None without an annotation, typed by its subclasses' class bodies,
# read through Any values: each object's own class's value, None or the subclass's list.
from typing import Any


class Base:
    values = None


class Ints(Base):
    values = [1, 2]


def show(x: Any) -> None:
    print(type(x).__name__, x.values, x.values is None)


show(Base())
show(Ints())
items: list[Any] = [Ints(), Base(), 3]
print([getattr(o, "values", "none") for o in items])
