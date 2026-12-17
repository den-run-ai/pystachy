from typing import Callable
from fractions import Fraction


def r(v: Fraction) -> int:
    return 123


class Obj:
    def __getattr__(self, name: str) -> Callable[[Fraction], int]:
        if name == "__radd__":
            return r
        raise AttributeError(name)


try:
    print(Fraction(1, 2) + Obj())
except TypeError as e:
    print("TypeError", e)
