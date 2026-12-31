from typing import Protocol

class Shape(Protocol):
    def area(self) -> float: ...

class Sq:
    def __init__(self, s: float) -> None:
        self.s = s
    def area(self) -> float:
        return self.s * self.s

class Circ:
    def area(self) -> float:
        return 3.0

def total(xs: list[Shape]) -> float:
    return sum(x.area() for x in xs)

print(total([Sq(2.0), Circ(), Sq(1.5)]))
