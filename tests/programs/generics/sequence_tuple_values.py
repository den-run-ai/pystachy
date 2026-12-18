# A function with a Sequence[T] parameter that is used as a value, through an alias of the
# annotation, or with a float return, where a tuple is its argument.
import functools
from collections.abc import Sequence
from typing import Callable

Ints = Sequence[int]
type Numbers = Sequence[int]


def size(xs: Sequence[int]) -> int:
    return len(xs) * 10 + sum(xs)


def scaled(xs: Sequence[int], k: int) -> int:
    return len(xs) * k


def aliased(xs: Ints) -> int:
    return len(xs) + sum(xs)


def named(xs: Numbers) -> int:
    return len(xs) + sum(xs)


def total(xs: Sequence[int]) -> float:
    return sum(xs)


def first(xs: Sequence[int]) -> float:
    if len(xs) == 0:
        return 0.5
    return xs[0]


class Box:
    def size(self, xs: Sequence[int]) -> int:
        return len(xs)


def main() -> None:
    pairs: list[tuple[int, int]] = [(1, 2), (3, 0)]
    print(sorted(pairs, key=size), list(map(size, pairs)))
    held: Callable[[tuple[int, ...]], int] = size
    print(held((1, 2)), held(()))
    part = functools.partial(scaled, (1, 2))
    print(part(3))
    bound = Box().size
    print(bound([1]), bound((1, 2)))
    print(aliased([1, 2]), aliased((3, 4, 5)), named([1, 2]), named((3, 4, 5)))
    r = total((1, 2))
    print(total([1, 2]), r, type(r).__name__)
    print(first([4]), first((4,)), first(()), first((4, 5)))
    s: float = total((3,))
    print(s, type(s).__name__)


main()
