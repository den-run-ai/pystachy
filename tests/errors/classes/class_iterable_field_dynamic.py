# error: an Any value as a value of Iterable[int], an interface, is not supported yet
# pystachy: dynamic-any
# An Any value is no stored interface, whose table its static type chooses (#1404).
from typing import Any, Iterable


class Info:
    span: Iterable[int]

    def __init__(self, span: Iterable[int]) -> None:
        self.span = span


def anything() -> Any:
    return [5, 6]


print(list(Info(anything()).span))
