# error: class_iterable_field_or.py:11: error: expected tuple[int, ...], got list[int]
# An Iterable field takes each value as the interface, but `a or b` of two types has none before
# the store: the parameter's annotation must be the field's (#1404).
from typing import Iterable


class Info:
    span: Iterable[int]

    def __init__(self, line: int, span: tuple[int, ...] | None = None) -> None:
        self.span = span or [line]


print(list(Info(1).span))
