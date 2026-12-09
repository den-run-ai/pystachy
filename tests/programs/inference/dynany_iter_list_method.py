# pystachy: dynamic-any
# An __iter__ or __reversed__ annotated -> Iterator[T] that returns iter() of a list, reached
# through Any: list(), for, iter(), next() and reversed() step through that very list (appends
# show), as CPython's list_iterator.
from typing import Any, Iterator


class Words:
    def __init__(self, items: list[str]) -> None:
        self.items: list[str] = items

    def __iter__(self) -> Iterator[str]:
        return iter(self.items)

    def __reversed__(self) -> Iterator[str]:
        return iter(self.items[::-1])


class Numbers:
    def __init__(self) -> None:
        self.items: list[int] = [3, 1, 2]

    def __iter__(self) -> Iterator[int]:
        return iter(self.items)


class Point:
    def __init__(self, x: int, y: int) -> None:
        self.x = x
        self.y = y

    def __repr__(self) -> str:
        return f"Point({self.x}, {self.y})"


class Points:
    def __init__(self) -> None:
        self.items: list[Point] = [Point(1, 2), Point(3, 4)]

    def __iter__(self) -> Iterator[Point]:
        return iter(self.items)


def as_list(x: Any) -> list[Any]:
    return list(x)


w = Words(["a", "b"])
print(as_list(w), as_list(Numbers()), as_list(Points()))
x: Any = w
for v in x:
    print("for", v)
it: Any = iter(x)
print(type(it).__name__, next(it))
w.items.append("c")  # (the iterator steps through the list itself)
print(list(it))
try:
    next(it)
except StopIteration:
    print("StopIteration")
print(sorted(Numbers()), sum(Numbers()), max(x), "".join(x), [p.x for p in Points()])
print(sorted(as_list(Numbers())), list(enumerate(x)))
r: Any = reversed(x)
print(type(r).__name__, list(r), list(reversed(x)))
