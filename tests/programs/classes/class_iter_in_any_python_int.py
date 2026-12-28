# pystachy: python-int
# pystachy: dynamic-any
# x in an object whose __iter__ returns an iterator object, for an Any x, where the items are
# promoting ints (#2259): __next__ gives each item, which is x or equals it, up to the first
# that does.
from typing import Any


class It:
    def __init__(self, xs: list[int]) -> None:
        self.xs = xs
        self.i = 0

    def __iter__(self) -> "It":
        return self

    def __next__(self) -> int:
        if self.i >= len(self.xs):
            raise StopIteration
        self.i += 1
        print("next", self.xs[self.i - 1])
        return self.xs[self.i - 1]


class Bag:
    def __init__(self, xs: list[int]) -> None:
        self.xs = xs

    def __iter__(self) -> It:
        return It(self.xs)


def held(x: Any, b: Bag) -> bool:
    return x in b


def missing(x: Any, b: Bag) -> bool:
    return x not in b


big = 2 ** 70
b = Bag([1, big, 3])
print(held(3, b), held(big, b), held(4, b), held(1.0, b), held("s", b), held(None, b))
print(missing(3, b), missing(big, b), missing(big + 1, b), missing(True, b))
