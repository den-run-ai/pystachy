# error: sequence_tuple_argument_rebound.py:8: error: expected tuple[int,int], got list[int] (compiling size(tuple[int,int], bool) for the call at
# CPython prints 3 2: the parameter holds a tuple, then a list
from collections.abc import Sequence


def size(xs: Sequence[int], more: bool) -> int:
    if more:
        xs = [1, 2, 3]
    return len(xs)


print(size((1, 2), True), size((1, 2), False))
