# Implicit and explicit iteration both find a builtin base's __iter__,
# including when the subclass also supplies a fallback for missing attributes.
from typing import Iterator, NamedTuple, Protocol


class Items(Protocol):
    def __iter__(self) -> Iterator[int]: ...


class L(list[int]):
    pass


class D(dict[int, int]):
    pass


class Hook(list[int]):
    def __getattr__(self, name: str) -> int:
        print("unexpected", name)
        return 0


class Pair(NamedTuple):
    a: int
    b: int


def check(p: Items) -> None:
    saved = p.__iter__
    print(list(p.__iter__()), list(p), list(saved()))


check(L([1, 2]))
check(D({3: 0, 4: 0}))
check(Hook([5, 6]))
check(Pair(7, 8))
