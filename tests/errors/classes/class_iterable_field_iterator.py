# error: expected Generator[int], got list_iterator[list[int], int]
# An Iterator field holds a generator, as it did: only an Iterable field is a stored interface,
# also in the second compilation that another class's Iterable field starts (#1404)
from typing import Iterable, Iterator


class Span:
    lines: Iterable[int]

    def __init__(self, lines: Iterable[int]) -> None:
        self.lines = lines


class Walker:
    it: Iterator[int]

    def __init__(self, it: Iterator[int]) -> None:
        self.it = it


print(list(Span([1]).lines), next(Walker(iter([1, 2])).it))
