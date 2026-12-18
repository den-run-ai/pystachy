# error: sequence_tuple_argument_stored.py:9: error: expected list[int], got tuple[int,int] (compiling Keep.__init__(tuple[int,int]) for the call at
# CPython prints 1 2: the field holds the list of one call and the tuple of the other, which no
# one type here is
from collections.abc import Sequence


class Keep:
    def __init__(self, xs: Sequence[int]) -> None:
        self.xs = xs


print(len(Keep([1]).xs), len(Keep((1, 2)).xs))
