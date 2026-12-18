# error: sequence_tuple_argument_static.py:12: error: expected list[str], got tuple[str]
# CPython prints 1: a static method is compiled once, for a list
from collections.abc import Sequence


class Box:
    @staticmethod
    def count(xs: Sequence[str]) -> int:
        return len(xs)


print(Box.count(("a",)))
