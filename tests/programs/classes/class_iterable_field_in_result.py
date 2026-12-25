# x in a class body's Iterable field takes the truth of what the held object's __contains__
# returns and passes on what it raises (#2178), after both operands are evaluated; a field that
# is None raises CPython's TypeError.
from typing import Iterable, Iterator, Optional


class Counted:
    def __init__(self, mode: int) -> None:
        self.mode = mode

    def __iter__(self) -> Iterator[int]:
        return iter([1])

    def __contains__(self, x: int) -> int:
        print("asked", x)
        if self.mode == 3:
            raise ValueError("no " + str(x))
        return self.mode


class Texty:
    def __iter__(self) -> Iterator[int]:
        return iter([1])

    def __contains__(self, x: int) -> str:
        return "" if x == 0 else "yes"


class Listy:
    def __iter__(self) -> Iterator[int]:
        return iter([1])

    def __contains__(self, x: int) -> list[int]:
        return [] if x == 0 else [x]


class Box:
    xs: Optional[Iterable[int]]

    def __init__(self, xs: Optional[Iterable[int]]) -> None:
        self.xs = xs


def left() -> int:
    print("left")
    return 1


def right(box: Box) -> Optional[Iterable[int]]:
    print("right")
    return box.xs


for mode in range(4):
    box = Box(Counted(mode))
    try:
        print(mode, left() in right(box), 5 not in box.xs)
    except ValueError as e:
        print("ValueError:", e)
print(0 in Box(Texty()).xs, 1 in Box(Texty()).xs, 0 not in Box(Texty()).xs)
print(0 in Box(Listy()).xs, 1 in Box(Listy()).xs, 1 not in Box(Listy()).xs)
for box in [Box([4]), Box(None)]:
    try:
        print(left() in right(box))
        print(4 not in box.xs)
    except TypeError as e:
        print("TypeError:", e)
