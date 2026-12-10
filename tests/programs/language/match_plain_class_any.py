# pystachy: dynamic-any
# A class pattern of a class that is not a dataclass, with a dynamic Any subject: isinstance(),
# then the attributes of the object it finds
from typing import Any


class Point:
    __match_args__ = ("x", "y")

    def __init__(self, x: int, y: int) -> None:
        self.x = x
        self.y = y


def f(v: Any) -> str:
    match v:
        case Point(0, y):
            return f"y {y}"
        case Point(x=x):
            return f"x {x}"
        case [a, b]:
            return f"pair {a} {b}"
        case _:
            return "other"


print(f(Point(0, 5)), f(Point(2, 3)), f([1, 2]), f(7), f("s"))
