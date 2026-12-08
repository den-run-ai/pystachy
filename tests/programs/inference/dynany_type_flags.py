# pystachy: dynamic-any
# Facts of a class that an Any value's type carries: is_dataclass() and a NamedTuple's
# isinstance(x, tuple), for classes boxed before and after the code that asks is compiled, a
# dataclass's subclass, NamedTuples and class objects
from dataclasses import dataclass, is_dataclass
from typing import Any, NamedTuple


def facts(what: str, x: Any) -> None:
    print(what, is_dataclass(x), isinstance(x, tuple))


@dataclass
class Point:
    x: int
    y: int


@dataclass
class Point3(Point):
    z: int


class Plain:
    def __init__(self, v: int) -> None:
        self.v = v


class Pair(NamedTuple):
    a: int
    b: str


facts("point", Point(1, 2))
facts("plain", Plain(3))
facts("pair", Pair(1, "b"))
facts("tuple", (1, 2))
facts("int", 5)
facts("point3", Point3(1, 2, 3))
facts("class Point", Point)
facts("class Plain", Plain)
facts("class Pair", Pair)


@dataclass
class Late:
    name: str


class LatePair(NamedTuple):
    k: str


facts("late", Late("x"))
facts("late pair", LatePair("k"))
facts("class Late", Late)
