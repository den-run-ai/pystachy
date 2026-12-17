# functools.reduce, a builtin in CPython, held in a ClassVar and called through self (#2117)
import functools
from typing import Callable, ClassVar


class Total:
    fold: ClassVar[Callable[[Callable[[int, int], int], list[int]], int]] = functools.reduce

    def of(self, xs: list[int]) -> int:
        return self.fold(lambda a, b: a + b, xs)


print(Total().of([1, 2, 3, 4]))
