# pystachy: dynamic-any
from typing import Any

class P:
    def __init__(self, x: int, y: int) -> None:
        self.x = x
        self.y = y
    def norm(self) -> int:
        return self.x * self.x + self.y * self.y
    def __repr__(self) -> str:
        return f"P({self.x}, {self.y})"
    def __eq__(self, o: object) -> bool:
        return isinstance(o, P) and o.x == self.x and o.y == self.y
    def __hash__(self) -> int:
        return hash((self.x, self.y))
a: Any = P(1, 2)
print(a, a.norm(), a.x, getattr(a, "y"), hasattr(a, "z"), isinstance(a, P), type(a).__name__)
setattr(a, "x", 5)
print(a.norm(), a == P(5, 2), a in [P(5, 2)], {a: 1}[P(5, 2)], a != P(0, 0))
m: Any = a.norm
print(m(), callable(m))
