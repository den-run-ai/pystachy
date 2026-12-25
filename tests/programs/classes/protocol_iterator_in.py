# x in the Iterator result of a Protocol's method (#2178): a generator or an iterator object is
# advanced up to the first match and keeps the rest, and an iterator whose class defines
# __contains__ is asked instead, which advances nothing.
from typing import Iterator, Protocol


class Source(Protocol):
    def stream(self) -> Iterator[int]: ...


class Yields:
    def stream(self) -> Iterator[int]:
        for i in range(6):
            yield i


class Upto:
    def __init__(self, n: int) -> None:
        self.i = 0
        self.n = n

    def __iter__(self) -> "Upto":
        return self

    def __next__(self) -> int:
        if self.i >= self.n:
            raise StopIteration
        self.i += 1
        return self.i - 1


class Counts:
    def stream(self) -> Iterator[int]:
        return Upto(6)


class Sticky:
    def __init__(self) -> None:
        self.i = 0

    def __iter__(self) -> "Sticky":
        return self

    def __next__(self) -> int:
        self.i += 1
        if self.i > 3:
            raise StopIteration
        return self.i

    def __contains__(self, x: int) -> bool:
        print("Sticky.__contains__", x)
        return x == 42


class Sticks:
    def stream(self) -> Iterator[int]:
        return Sticky()


def show(s: Source) -> None:
    it = s.stream()
    print(2 in it)
    print(list(it))
    it = s.stream()
    print(42 in it, 9 not in it)
    print(list(it))
    it = s.stream()
    print(4 not in it, next(it, -1), 0 in it, next(it, -1))


show(Yields())
show(Counts())
show(Sticks())
