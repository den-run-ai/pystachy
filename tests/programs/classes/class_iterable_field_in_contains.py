# x in a class body's Iterable field calls the __contains__ of the class of the object it holds
# (#2178), a subclass's own too, and iterates over an object whose class defines none.
from typing import Iterable, Iterator


class Evens:
    def __iter__(self) -> Iterator[int]:
        print("Evens.__iter__")
        return iter([0, 2, 4])

    def __contains__(self, x: int) -> bool:
        print("Evens.__contains__", x)
        return x % 2 == 0


class Base:
    def __iter__(self) -> Iterator[int]:
        print("Base.__iter__")
        return iter([1, 2, 3])


class Always(Base):
    def __contains__(self, x: object) -> bool:
        print("Always.__contains__", x)
        return True


class Plain(Base):
    pass


class Heir(Always):
    def __iter__(self) -> Iterator[int]:
        print("Heir.__iter__")
        return iter([9])


class Box:
    xs: Iterable[int]

    def __init__(self, xs: Iterable[int]) -> None:
        self.xs = xs


def pick(kind: int) -> Base:
    return Base() if kind == 0 else Always() if kind == 1 else Plain() if kind == 2 else Heir()


def has(box: Box, x: int) -> bool:
    return x in box.xs


b = Box(Evens())
print(100 in b.xs)
print(3 in b.xs)
print(3 not in b.xs, 4 not in b.xs)
print(has(b, 6), has(Box([1, 3]), 6), has(Box([1, 6]), 6))
for kind in range(4):
    held = Box(pick(kind))
    print(kind, 2 in held.xs, 9 in held.xs, 9 not in held.xs)
print([x for x in b.xs], sum(Box(pick(1)).xs), list(Box(pick(3)).xs))
