# pystachy: dynamic-any
# dataclasses.is_dataclass() of a value held in Any: True for an object of a dataclass and for a
# dataclass's class object (type(x) too), False for any other value, as CPython answers; it was
# always False
import dataclasses
from dataclasses import dataclass
from typing import Any


@dataclass
class Point:
    x: int
    y: int


@dataclass
class Point3(Point):
    z: int = 0


@dataclass(frozen=True)
class Frozen:
    name: str


class Plain:
    def __init__(self) -> None:
        self.x = 1


def f() -> int:
    return 1


def main() -> None:
    values: list[Any] = [Point(1, 2), Point3(1, 2, 3), Frozen("a"), Plain(), 3, "s", None, [1], {"k": 1}, (1, 2), 2.5, f]
    for v in values:
        print(dataclasses.is_dataclass(v), dataclasses.is_dataclass(type(v)))
    classes: list[Any] = [Point, Point3, Frozen, Plain, int, str]
    print([dataclasses.is_dataclass(c) for c in classes])
    p: Any = Point(4, 5)
    if dataclasses.is_dataclass(p):
        print("fields", [fl.name for fl in dataclasses.fields(Point)])


main()
