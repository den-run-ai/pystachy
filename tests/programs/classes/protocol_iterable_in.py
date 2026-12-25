# x in the Iterable result of a Protocol's method, and in a value of a Protocol that declares
# __iter__, asks the object it holds (#2178): a str's substring test, a class's __contains__,
# and the items of a list, a tuple or a range.
from typing import Iterable, Iterator, Protocol


class HasNames(Protocol):
    def names(self) -> Iterable[str]: ...


class Numbers(Protocol):
    def __iter__(self) -> Iterator[int]: ...


class Letters(Protocol):
    def __iter__(self) -> Iterator[str]: ...


class Text:
    def names(self) -> Iterable[str]:
        return "abc"


class Words:
    def names(self) -> list[str]:
        return ["abc", "b"]


class Pair:
    def names(self) -> tuple[str, ...]:
        return ("bc", "x")


class Evens:
    def __iter__(self) -> Iterator[int]:
        print("Evens.__iter__")
        return iter([0, 2])

    def __contains__(self, x: int) -> bool:
        print("Evens.__contains__", x)
        return x % 2 == 0


def show(h: HasNames) -> None:
    print("bc" in h.names(), "b" in h.names(), "ab" not in h.names(), "x" in h.names())


def has(ns: Numbers, x: int) -> bool:
    return x in ns


def lacks(ls: Letters, x: str) -> bool:
    return x not in ls


show(Text())
show(Words())
show(Pair())
holders: list[HasNames] = [Text(), Words(), Pair()]
print([h for h in range(3) if "bc" in holders[h].names()], any("c" in h.names() for h in holders))
print(has(Evens(), 10))
print(has(Evens(), 3))
print(has([1, 2], 2), has((1, 2), 3), has(range(3), 2), has({4, 5}, 5), has({6: "a"}, 7))
print(lacks("abc", "bc"), lacks("abc", "cb"), lacks(["abc"], "bc"), lacks(("bc",), "bc"))
print(sum(Evens()))
