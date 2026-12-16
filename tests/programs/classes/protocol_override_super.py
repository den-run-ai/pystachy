# A subclass's override that calls super() runs when called through the protocol, also from a base-typed local
from typing import Protocol


class Shape(Protocol):
    def area(self) -> float: ...

    def name(self) -> str: ...


class Rect:
    def __init__(self, w: float, h: float) -> None:
        self.w = w
        self.h = h

    def area(self) -> float:
        return self.w * self.h

    def name(self) -> str:
        return "rect"


class Square(Rect):
    def __init__(self, s: float) -> None:
        super().__init__(s, s)

    def name(self) -> str:
        return "square/" + super().name()


def describe(s: Shape) -> str:
    return f"{s.name()}:{s.area()}"


shapes: list[Shape] = [Rect(2.0, 3.0), Square(2.5)]
print([describe(s) for s in shapes])
r: Rect = Square(1.5)
print(describe(r))
