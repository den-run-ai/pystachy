# error: sequence_tuple_argument_mutable.py:10: error: expected list[int], got tuple[int,int]
# CPython prints 2: a tuple is no MutableSequence
from collections.abc import MutableSequence


def size(xs: MutableSequence[int]) -> int:
    return len(xs)


print(size((1, 2)))
