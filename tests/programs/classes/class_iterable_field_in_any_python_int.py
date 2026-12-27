# pystachy: python-int
# pystachy: dynamic-any
# x in an Iterable[int] or Iterator[int] field for an Any x, where ints promote (#2259): the
# object the field holds is asked first, a class's __contains__ with what x holds, and then its
# items are compared with x, an int past 64 bits exactly; an iterator keeps the rest.
from typing import Any, Iterable, Iterator


class Evens:
    def __contains__(self, x: object) -> bool:
        print("Evens.__contains__", x)
        return isinstance(x, int) and x % 2 == 0

    def __iter__(self) -> Iterator[int]:
        print("Evens.__iter__")
        yield 0
        yield 2


class Box:
    def __init__(self, xs: Iterable[int]) -> None:
        self.xs = xs


class Walk:
    def __init__(self, it: Iterator[int]) -> None:
        self.it = it


def held(x: Any, b: Box) -> bool:
    return x in b.xs


def missing(x: Any, b: Box) -> bool:
    return x not in b.xs


def walked(x: Any, w: Walk) -> bool:
    return x in w.it


big = 2 ** 70
print(held(2, Box([1, 2])), held(3, Box({1, 2})), held(big, Box([1, big])), held(2.0, Box([1, 2])), held(True, Box({0, 1})))
print(missing(big, Box([1, big])), missing(big + 1, Box([1, big])), missing("s", Box([1, 2])), missing(None, Box({1: "a"})))
evens = Box(Evens())
print(held(2, evens), held(big, evens), held(2.0, evens), held("s", evens), missing(3, evens))
w = Walk(iter([1, 2, big, 4, 5]))
print(walked(2, w), walked(float(big), w), list(w.it), walked(4, w))
