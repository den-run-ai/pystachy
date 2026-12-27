# pystachy: python-int
# pystachy: dynamic-any
# x in a stored Protocol value of promoting ints, where the Any x holds an object whose class
# defines __eq__ (#2259): each item's own == declines, so x's __eq__ runs with the item, in the
# items' order and up to the first that it equals, a generator's later items staying unread.
from typing import Any, Iterator, Protocol


class Source(Protocol):
    def __iter__(self) -> Iterator[int]: ...


class Holder:
    def __init__(self, src: Source) -> None:
        self.src = src


class Two:
    def __eq__(self, other: object) -> bool:
        print("Two.__eq__", other)
        return other == 2


class Wide:
    def __eq__(self, other: object) -> bool:
        print("Wide.__eq__", other)
        return other == 2 ** 70


def held(x: Any, h: Holder) -> bool:
    return x in h.src


def missing(x: Any, h: Holder) -> bool:
    return x not in h.src


def gen(xs: list[int]) -> Iterator[int]:
    for x in xs:
        print("yield", x)
        yield x


big = 2 ** 70
print(held(Two(), Holder([1, 2, 3])))
print(held(Two(), Holder([1, big, 3])))
print(held(Wide(), Holder([1, big, 3])))
print(missing(Wide(), Holder(gen([big + 1, big, 3]))))
print(held(Two(), Holder(gen([1, 2, 3]))))
print(missing(Two(), Holder(gen([big, -big]))))
