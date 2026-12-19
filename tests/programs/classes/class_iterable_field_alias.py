# However a class body's field names Iterable, it holds the stored interface (#1404):
# through an import's alias, a module's attribute, Optional, a quoted annotation, or a type alias
# of the module.
import collections.abc as cabc
import typing as t
from typing import Iterable, Iterable as It, Optional, TypeAlias

Ints = Iterable[int]
Names: TypeAlias = "Iterable[str]"
MaybeInts = Ints | None


class Spelled:
    one: It[int]
    two: t.Iterable[int]
    three: cabc.Iterable[int]
    four: Optional[It[int]]
    five: "t.Iterable[str]"

    def __init__(self, one: It[int], two: t.Iterable[int], three: cabc.Iterable[int], four: Optional[It[int]] = None) -> None:
        self.one = one
        self.two = two
        self.three = three
        self.four = four
        self.five = ("p", "q")


class Aliased:
    span: Ints
    names: Names
    more: MaybeInts

    def __init__(self, span: Ints, names: Names, more: MaybeInts = None) -> None:
        self.span = span
        self.names = names
        self.more = more


a = Spelled([1], (2,), range(3, 4))
b = Spelled({4}, [5], (6,), [7])
print(list(a.one), list(a.two), list(a.three), a.four, list(a.five))
print(list(b.one), list(b.two), list(b.three), list(b.four) if b.four else None, "".join(b.five))
c = Aliased([1, 2], "ab")
d = Aliased(range(2), ("x",), (5,))
print(list(c.span), list(c.names), c.more, list(d.span), list(d.names), list(d.more) if d.more else None)
