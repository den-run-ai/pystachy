from typing import Callable
from fractions import Fraction


class Obj:
    def __init__(self) -> None:
        self.__radd__: Callable[[Fraction], int] = lambda v: 123


try:
    print(Fraction(1, 2) + Obj())
except TypeError as e:
    print("TypeError", e)
