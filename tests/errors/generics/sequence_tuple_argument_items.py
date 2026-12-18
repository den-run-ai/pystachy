# error: sequence_tuple_argument_items.py:10: error: expected list[int], got tuple[str,str]
# CPython prints 2: a tuple of str is no Sequence[int]
from collections.abc import Sequence


def size(xs: Sequence[int]) -> int:
    return len(xs)


print(size(("a", "b")))
