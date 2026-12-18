# error: class_iterable_field_isinstance.py:14: error: isinstance() of a value of Iterable[int] is only supported with the program's classes as its second argument
# What an Iterable field holds is known only when the program runs: a test of its builtin type
# is rejected rather than answered from the annotation (#1404).
from typing import Iterable


class Info:
    span: Iterable[int]

    def __init__(self, span: Iterable[int]) -> None:
        self.span = span


print(isinstance(Info([1]).span, list))
