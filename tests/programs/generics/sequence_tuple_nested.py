# Tuples for the Sequence[T] parameters of nested functions, methods of a class without
# subclasses, a function that calls itself with a slice and a generic function
from collections.abc import Sequence
from typing import Callable, TypeVar

T = TypeVar("T")


class Box:
    def __init__(self) -> None:
        self.n = 0

    def add(self, xs: Sequence[int]) -> "Box":
        for x in xs:
            self.n += x
        return self


def outer(k: int) -> int:
    seen = 0

    def inner(xs: Sequence[int]) -> int:
        nonlocal seen
        seen += len(xs)
        return k + len(xs)

    a = inner((1, 2)) + inner([1]) + inner(tuple([1, 2, 3]))
    return a * 100 + seen


def make(k: int) -> Callable[[Sequence[int]], int]:
    def inner(xs: Sequence[int]) -> int:
        return k + len(xs)

    print(inner((1, 2, 3)))
    return inner


def last(xs: Sequence[T]) -> T:
    return xs[-1]


def depth(xs: Sequence[int]) -> int:
    if len(xs) == 0:
        return 0
    return 1 + depth(xs[1:])


def relay(xs: Sequence[int]) -> int:
    return sum(xs) + depth(xs)


print(Box().add((1, 2)).add([3]).add(tuple([4, 5])).n)
print(outer(10), make(5)([1]))
print(last((1, 2)), last(["a"]), last(tuple(["x", "y"])))
print(depth((1, 2, 3)), depth([1]), depth(tuple([1, 2])))
print(relay((1, 2, 3)), relay([4]), relay(tuple([5, 6])))
