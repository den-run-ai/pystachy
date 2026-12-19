# error: class_iterable_field_own_error.py:14: error: can only concatenate list (not "str") to list
# A program that uses a class with an Iterable field is compiled a second time, and that
# compilation reports the program's own error, not the field's annotation (#1404).
from typing import Iterable


class Info:
    span: Iterable[int]

    def __init__(self, span: Iterable[int]) -> None:
        self.span = span


print(list(Info([1]).span) + "x")
