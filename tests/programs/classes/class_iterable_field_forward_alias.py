from __future__ import annotations

from typing import Iterable


class Bag:
    xs: Ints

    def __init__(self, xs: Ints) -> None:
        self.xs = xs


Ints = Iterable[int]

b = Bag([1, 2, 3])
print(sum(b.xs))
print(sorted(Bag((5, 4)).xs))
