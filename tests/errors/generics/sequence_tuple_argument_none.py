# error: sequence_tuple_argument_none.py:14: error: expected list[int], got tuple[int, ...] | None
# CPython prints 3: the tuple may be None, which the parameter does not take
from collections.abc import Sequence


def size(xs: Sequence[int]) -> int:
    return len(xs)


def pick(flag: bool) -> tuple[int, ...] | None:
    return tuple([1, 2, 3]) if flag else None


print(size(pick(True)))
