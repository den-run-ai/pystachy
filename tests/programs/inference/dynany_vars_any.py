# pystachy: dynamic-any
# vars(x) and x.__dict__ of an object held in Any where they are printed or copied: a dict of its
# attributes in insertion order; the printed text is made once all print() arguments are evaluated,
# while a value without a __dict__ raises CPython's error as vars() is evaluated; a copy holds
# the attributes' objects themselves
from dataclasses import dataclass
from typing import Any


class Point:
    def __init__(self, x: int, y: int) -> None:
        self.x = x
        self.y = y
        self.label = "p"


class Point3(Point):
    def __init__(self, x: int, y: int, z: int) -> None:
        super().__init__(x, y)
        self.z = z


@dataclass
class Item:
    name: str
    price: float
    tags: list[Any]


class Slotted:
    __slots__ = ("a",)

    def __init__(self) -> None:
        self.a = 1


def moved(p: Any) -> str:
    p.x = 99
    return "moved"


def side(tag: str) -> str:
    print("side", tag)
    return tag


def show(o: Any) -> None:
    try:
        print(vars(o), side("after vars"))
    except TypeError as e:
        print("TypeError", e)
    try:
        print(o.__dict__, side("after __dict__"))
    except AttributeError as e:
        print("AttributeError", e)


def main() -> None:
    p: Any = Point(1, 2)
    print(vars(p))
    print(p.__dict__)
    print(str(vars(p)), repr(p.__dict__), f"{vars(p)}")
    print(vars(p), moved(p))
    d = dict(vars(p))
    d["x"] = 5
    print(d, p.x)
    c = p.__dict__.copy()
    c["new"] = True
    print(c, sorted(dict(vars(p)).keys()))
    for k, v in dict(vars(p)).items():
        print(k, v)
    q: Any = Point3(1, 2, 3)
    print(vars(q))
    i: Any = Item("pen", 1.5, ["a", "b"])
    print(vars(i))
    copied = vars(i).copy()
    copied["tags"].append("c")
    print(i.tags)
    for o in [3, "s", None, [1], {"k": 1}, (1,), 2.5, True, Slotted()]:
        show(o)


main()
