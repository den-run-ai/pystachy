# error: sequence_tuple_argument_virtual.py:17: error: expected list[int], got tuple[int,int,int]
# CPython prints 3 6: a method that subclasses override is compiled once, for a list
from collections.abc import Sequence


class Base:
    def size(self, xs: Sequence[int]) -> int:
        return len(xs)


class Twice(Base):
    def size(self, xs: Sequence[int]) -> int:
        return 2 * len(xs)


def run(o: Base) -> int:
    return o.size((1, 2, 3))


print(run(Base()), run(Twice()))
