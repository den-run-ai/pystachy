# pystachy: dynamic-any
# Documented deviation (docs/language/compatibility.md#dynamic-any-opt-in-prototype): a sequence
# pattern of an Any subject takes an object of a deque subclass whose class defines its own
# __len__, __iter__ or __getitem__ as no sequence, where CPython unpacks it through its iterator
# after len(). Each such object below falls through to "other" here; CPython prints "two 7 8",
# then "two 1 2", then "len" and "two 1 2". A subclass that keeps deque's own methods matches.
# dynany_match_deque_template.py has a subclass of deque without its item type.
from collections import deque
from typing import Any, Iterator


class Items(deque[int]):
    def __iter__(self) -> Iterator[int]:
        return iter([7, 8])


class Index(deque[int]):
    def __getitem__(self, i: int) -> int:
        return 99


class Size(deque[int]):
    def __len__(self) -> int:
        print("len")
        return 2


class Kept(deque[int]):
    def total(self) -> int:
        return sum(self)


def show(x: Any) -> None:
    match x:
        case [a, b]:
            print("two", a, b)
        case _:
            print("other")


def main() -> None:
    show(Items([1, 2]))
    show(Index([1, 2]))
    show(Size([1, 2]))
    show(Kept([1, 2]))
    show(deque([3, 4]))


main()
