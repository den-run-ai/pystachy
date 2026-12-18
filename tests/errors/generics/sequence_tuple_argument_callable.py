# error: sequence_tuple_argument_callable.py:12: error: expected list[int], got tuple[int,int]
# CPython prints 2: a function held as a value is the one compiled for a list
from collections.abc import Sequence
from typing import Callable


def size(xs: Sequence[int]) -> int:
    return len(xs)


held: Callable[[Sequence[int]], int] = size
print(held((1, 2)))
