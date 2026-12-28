# pystachy: python-int
# pystachy: dynamic-any
# x in a stored Protocol value whose __iter__ gives promoting ints, for an Any x (#2259): each
# item is the same object as x or equals it, as CPython tests it, so a float or a bool equal to
# an item is found, and an int past 64 bits is compared exactly. Boxing the item for the first
# test branches; the search's phi named the block before that branch.
from typing import Any, Iterator, Protocol


class Source(Protocol):
    def __iter__(self) -> Iterator[int]: ...


class Holder:
    def __init__(self, src: Source) -> None:
        self.src = src


def held(x: Any, h: Holder) -> bool:
    return x in h.src


def missing(x: Any, h: Holder) -> bool:
    return x not in h.src


def gen(xs: list[int]) -> Iterator[int]:
    for x in xs:
        yield x


class Steps:
    def __init__(self, xs: list[int]) -> None:
        self.xs = xs

    def __iter__(self) -> Iterator[int]:
        for x in self.xs:
            print("step", x)
            yield x


class Evens:
    def __contains__(self, x: int) -> bool:
        print("Evens.__contains__", x)
        return x % 2 == 0

    def __iter__(self) -> Iterator[int]:
        print("Evens.__iter__")
        yield 0
        yield 2


print(held(2, Holder([1, 2])), held(3, Holder([1, 2])))  # True False
big = 2 ** 70
items: list[int] = [0, 1, 2, big, -big, 2 ** 63, -(2 ** 63)]
needles: list[Any] = [2, 3, 2.0, 2.5, True, False, "2", None, big, big + 1, -big, float(big), 2 ** 63, 2 ** 63 - 1, -(2 ** 63), float("nan"), (1, 2)]
for x in needles:
    print(repr(x), held(x, Holder(items)), missing(x, Holder(items)), held(x, Holder(gen(items))), held(x, Holder(iter(items))), held(x, Holder(set(items))), held(x, Holder(frozenset(items))), held(x, Holder({k: "" for k in items})), held(x, Holder((0, 1, 2))))
steps = Holder(Steps([1, big, 3]))
print(held(big, steps), held(3.0, steps), held("s", steps), missing(4, steps))
evens = Holder(Evens())
print(held(2, evens), held(3, evens), held(big, evens), missing(big + 1, evens))
