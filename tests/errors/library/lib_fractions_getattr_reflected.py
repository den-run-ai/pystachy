# error: Obj has no method __rsub__(), which the operator's reflected call needs: CPython looks it up on the class and raises TypeError, where this would call what Obj.__getattr__() gives for '__rsub__' (define a method __rsub__())
# Fraction - Obj(), whose class supplies __rsub__ only through __getattr__(): CPython looks the
# reflected method up on the class, never calls __getattr__() and raises TypeError.
from typing import Callable
from fractions import Fraction


def r(v: Fraction) -> int:
    return 123


class Obj:
    def __getattr__(self, name: str) -> Callable[[Fraction], int]:
        if name == "__rsub__":
            return r
        raise AttributeError(name)


try:
    print(Fraction(1, 2) - Obj())  # CPython: TypeError, not 123
except TypeError as e:
    print("TypeError", e)
