# lib's stand-in for a function CPython implements in C (operator.add) does not bind to an
# instance it is read through as a class default (#2117)
import operator
from typing import Callable


class Op:
    apply: Callable[[int, int], int] = operator.add

    def __init__(self, name: str) -> None:
        self.name = name


plus = Op("+")
times = Op("*")
times.apply = operator.mul
for op in [plus, times]:
    print(op.name, op.apply(6, 7))
