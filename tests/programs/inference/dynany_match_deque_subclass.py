# pystachy: dynamic-any
# match of an Any subject that holds an object of a collections.deque subclass: a sequence
# pattern takes it, as it takes a deque (#1930)
from collections import deque
from typing import Any


class History(deque[int]):
    def last(self) -> int:
        return self[-1]


def describe(v: Any) -> str:
    match v:
        case [x]:
            return f"one {x}"
        case [x, *rest]:
            return f"{x} then {len(rest)} more"
        case _:
            return "no sequence"


def main() -> None:
    h = History([3, 1, 4])
    values: list[Any] = [h, History([7]), History(), deque([2, 7]), "x"]
    for v in values:
        print(type(v).__name__, describe(v))
    print(h.last())


main()
