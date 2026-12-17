# error: Obj has no method __radd__(), which the operator's reflected call needs: CPython looks it up on the class and raises TypeError, where this would call the callable in field Obj.__radd__ (define a method __radd__())
# Fraction + Obj(), whose __radd__ is only an instance field: CPython looks the reflected method
# up on the class, finds none and raises TypeError, so the field's callable never runs.
from typing import Callable
from fractions import Fraction


class Obj:
    def __init__(self) -> None:
        self.__radd__: Callable[[Fraction], int] = lambda v: 123


try:
    print(Fraction(1, 2) + Obj())  # CPython: TypeError, not 123
except TypeError as e:
    print("TypeError", e)
