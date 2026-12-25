# Documented deviation: x in a stored Iterable whose object's class defines __contains__ raises
# NotImplementedError where the method's parameter does not take a value of x's type
# (docs/language/compatibility.md#functions-and-object-identity). CPython calls the method with
# x as it is. Pystachy calls it with a value of the parameter's declared type, or of the items'
# type for a parameter annotated object or left without one, also for an x that may be None and
# is not; an object without __contains__ compares x with its items, as CPython does.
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
print(4 in box.xs, maybe(3) in box.xs, 3 in listed.xs, maybe(2) in listed.xs)
for probe in range(6):
    try:
        if probe == 0:
            print(True in box.xs)
        elif probe == 1:
            print(4.0 not in box.xs)
        elif probe == 2:
            print(maybe(-1) in box.xs)
        elif probe == 3:
            print(None in listed.xs)
        elif probe == 4:
            print("a" not in listed.xs)
        else:
            print(maybe(-1) in listed.xs)
    except NotImplementedError as e:
        print("NotImplementedError:", e)
print(True in Box([1]).xs, 4.0 in Box([4]).xs, maybe(-1) in Box([4]).xs, "a" in Box({4}).xs)
