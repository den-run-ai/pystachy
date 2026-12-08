# pystachy: dynamic-any
# Documented deviation (docs/language/compatibility.md#dynamic-any-opt-in-prototype), as in
# dynany_match_deque_override.py, for a subclass of deque without its item type: a class the
# program specializes for the objects it makes, here only after show() is compiled. Its object
# falls through to "other" here, where CPython prints "two 5 6"; a deque matches.
from collections import deque
from typing import Any


class Loose(deque):
    def __getitem__(self, i: int) -> int:
        return 99


def show(x: Any) -> None:
    match x:
        case [a, b]:
            print("two", a, b)
        case _:
            print("other")


def main() -> None:
    show(Loose([5, 6]))
    show(deque([3, 4]))


main()
