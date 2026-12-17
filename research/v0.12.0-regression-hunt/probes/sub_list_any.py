# pystachy: dynamic-any
from typing import Any
class L(list[int]):
    def total(self) -> int:
        return sum(self)
a: Any = L([1, 2])
xs: Any = [a, L([5])]
print(xs, xs[0].total(), L([1, 2]) in xs, xs.index(L([5])), type(xs[1]).__name__, xs[0] == [1, 2])
d: Any = {"k": L([9])}
print(d["k"].total(), d == {"k": [9]})
