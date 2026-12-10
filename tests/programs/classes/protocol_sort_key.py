# sorted(), max() and min() with keys that call protocol methods over values of two classes
from typing import Protocol


class Ranked(Protocol):
    def rank(self) -> int: ...

    def label(self) -> str: ...


class P:
    def __init__(self, r: int) -> None:
        self.r = r

    def rank(self) -> int:
        return self.r

    def label(self) -> str:
        return f"P{self.r}"


class Q:
    def __init__(self, r: int, s: str) -> None:
        self.r = r
        self.s = s

    def rank(self) -> int:
        return -self.r

    def label(self) -> str:
        return self.s


xs: list[Ranked] = [P(3), Q(1, "q1"), P(-5), Q(-4, "q-4")]
print([x.label() for x in sorted(xs, key=lambda x: x.rank())])
print(max(xs, key=lambda x: x.rank()).label(), min(x.rank() for x in xs))
