# f(*o) and print(*o) of an object whose class iterates (a bytearray, a class of the program's with
# an __iter__ that yields, returns an iterator object or iter() of a list): its items are taken
# where the star stands, as a new list, as CPython's call extends its arguments with them
from collections.abc import Iterator


class Pair:
    def __init__(self, a: int, b: int) -> None:
        self.a = a
        self.b = b

    def __iter__(self):
        print("iterating")
        yield self.a
        yield self.b


class Countdown:
    def __init__(self, n: int) -> None:
        self.n = n

    def __iter__(self) -> "Countdown":
        return self

    def __next__(self) -> int:
        if self.n == 0:
            raise StopIteration
        self.n -= 1
        return self.n


class Bag:
    def __init__(self) -> None:
        self.items = ["x", "y"]

    def __iter__(self) -> Iterator[str]:
        return iter(self.items)


def three(a: int, b: int, c: int) -> int:
    return a + b + c


def two(a: int, b: int) -> int:
    return a * 10 + b


def note(s: str) -> int:
    print("eval", s)
    return 0


def grow(b: bytearray) -> int:
    b.append(122)
    return 1


b = bytearray(b"xy")
print(*b)
print(*b, sep="-")
print(two(*b), max(*b))
print(three(*b, grow(b)), len(b))
p = Pair(3, 4)
print(note("before"), *p, note("after"))
print(two(*p), three(*p, 5))
print(*Countdown(3))
bag = Bag()
print(*bag, *bag)
print(*bytearray(), "|")
