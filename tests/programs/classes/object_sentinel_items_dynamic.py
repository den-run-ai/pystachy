# pystachy: dynamic-any
# With dynamic Any, a sentinel annotated Final[Any] reaches a parameter of a list of objects or of
# enum members as the object() it is, as without the directive (object_sentinel_items.py): the
# specialization that takes it decides p is _dummy, so the other branch needs no list made Any.
# Given left out, passed by name and passed on to another sentinel parameter.
from enum import Enum
from typing import Any, Final

_dummy: Final[Any] = object()


class Color(Enum):
    RED = 1
    BLUE = 2


class Item:
    def __init__(self, n: int) -> None:
        self.n = n


class C:
    def __init__(self, items: list[Item], colors: list[Color]) -> None:
        self.items = items
        self.colors = colors

    def copy(self, items: list[Item] = _dummy, colors: list[Color] = _dummy) -> "C":
        return C(items if items is not _dummy else self.items, colors if colors is not _dummy else self.colors)

    def again(self, items: list[Item] = _dummy) -> "C":
        return self.copy(items)

    def first(self, items: list[Item] = _dummy) -> int:
        if items is _dummy:
            items = self.items
        return items[0].n


c = C([Item(1)], [Color.RED])
print(c.copy().items[0].n, c.copy([Item(2)]).items[0].n, c.copy().items is c.items)
print(c.copy(colors=[Color.BLUE]).colors[0].name, c.copy().colors is c.colors, c.copy(_dummy, _dummy).items is c.items)
print(c.again().items is c.items, c.again([Item(3)]).items[0].n, c.first(), c.first([Item(4)]), c.first(_dummy))
