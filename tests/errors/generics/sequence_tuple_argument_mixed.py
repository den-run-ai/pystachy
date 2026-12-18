# error: sequence_tuple_argument_mixed.py:10: error: expected list[int | str], got tuple[int,str]
# CPython prints 2: a tuple of an int and a str is no tuple of one item type
from collections.abc import Sequence


def size(xs: Sequence[int | str]) -> int:
    return len(xs)


print(size((1, "a")))
