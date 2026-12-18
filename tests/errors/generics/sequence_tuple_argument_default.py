# error: sequence_tuple_argument_default.py:7: error: expected list[int], got tuple[int,int]
# A tuple as a Sequence[T] parameter's default is not an argument: the function is compiled as
# annotated, with a list (only the empty tuple default of a parameter that is only read is one).
from collections.abc import Sequence


def total(xs: Sequence[int] = (1, 2)) -> int:
    return sum(xs)


print(total())
