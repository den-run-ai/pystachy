# pystachy: dynamic-any
# A sequence pattern of an Any subject keeps CPython's order: after *_ each later item is read at
# the subject's length then (GET_LEN), so an item's __eq__ that grows the list moves it; without
# a star wildcard every item is read before any subpattern runs. A NamedTuple's object is a
# tuple to it
from typing import Any, NamedTuple


class Pair(NamedTuple):
    a: int
    b: int


class Grower:
    def __init__(self, target: list[Any]) -> None:
        self.target = target

    def __eq__(self, other: Any) -> bool:
        self.target.append(99)
        return True


def main() -> None:
    xs: list[Any] = []
    xs.append(Grower(xs))
    xs.append(1)
    xs.append(2)
    v: Any = xs
    match v:
        case [0, *_, last]:
            print("lazy last", last, len(xs))
    ys: list[Any] = []
    ys.append(Grower(ys))
    ys.append(1)
    ys.append(2)
    w: Any = ys
    match w:
        case [0, mid, last]:
            print("eager", mid, last, len(ys))
        case _:
            print("no match", len(ys))
    p: Any = Pair(1, 2)
    match p:
        case (x, y):
            print("pair", x, y)
    match p:
        case [only]:
            print("one", only)
        case [*items]:
            print("items", items)


main()
