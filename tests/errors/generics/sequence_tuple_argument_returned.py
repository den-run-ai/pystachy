# error: sequence_tuple_argument_returned.py:7: error: expected list[int], got tuple[int,int] (compiling same(tuple[int,int]) for the call at
# CPython prints (1, 2): the function returns its tuple, where it is declared to return a list
from collections.abc import Sequence


def same(xs: Sequence[int]) -> Sequence[int]:
    return xs


print(same((1, 2)))
