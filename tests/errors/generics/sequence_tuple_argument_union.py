# error: sequence_tuple_argument_union.py:14: error: expected list[int] | None, got tuple[int,int,int]
# Union[Sequence[T], None] is the list or None: only Sequence[T], Sequence[T] | None and
# Optional[Sequence[T]] take a tuple argument.
from collections.abc import Sequence
from typing import Union


def size(xs: Union[Sequence[int], None]) -> int:
    if xs is None:
        return -1
    return len(xs) + sum(xs)


print(size((3, 4, 5)))
