# pystachy: dynamic-any
# A call through an Any value converts its argument to the parameter's type, a list for a
# Sequence[T] parameter: a tuple raises the annotation's TypeError there, where CPython gives 3
# (as does a call the compiler can see, which compiles the method again for the tuple).
from collections.abc import Sequence
from typing import Any


class Box:
    def __init__(self) -> None:
        self.n = 0

    def add(self, xs: Sequence[int]) -> int:
        for x in xs:
            self.n += x
        return self.n


def main() -> None:
    a: Any = Box()
    try:
        print(a.add((1, 2)))
    except TypeError as e:
        print("TypeError", e)
    print(Box().add((3, 4)))


main()
