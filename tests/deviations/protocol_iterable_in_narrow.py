# Documented deviation: x in a stored Iterable whose object's class defines __contains__ calls
# the method only with an x that its parameter takes: one of its declared type, or of the items'
# type for a parameter annotated object or left without an annotation, also an x that may be
# None and is not. Any other x is compared with the object's items and the method is not
# called, where CPython calls it with x as it is: the answers differ where __contains__ does
# not agree with __iter__ (docs/language/compatibility.md#functions-and-object-identity).
from typing import Iterable, Iterator, Optional


class Evens:
    def __iter__(self) -> Iterator[int]:
        return iter([0, 2, 4])

    def __contains__(self, x: int) -> bool:
        print("Evens.__contains__", x)
        return x % 2 == 0


class Listed:
    def __init__(self) -> None:
        self.items = [1, 3]

    def __iter__(self) -> Iterator[int]:
        return iter(self.items)

    def __contains__(self, x: object) -> bool:
        print("Listed.__contains__", x)
        return x in self.items


class Box:
    xs: Iterable[int]

    def __init__(self, xs: Iterable[int]) -> None:
        self.xs = xs


def maybe(n: int) -> Optional[int]:
    return n if n >= 0 else None


box = Box(Evens())
listed = Box(Listed())
print(8 in box.xs, maybe(3) in box.xs, 3 in listed.xs, maybe(2) in listed.xs)
print(True in box.xs, 8.0 in box.xs, 4.0 in box.xs)
print(None in listed.xs, "a" in listed.xs, maybe(-1) in listed.xs, 3.0 in listed.xs)
