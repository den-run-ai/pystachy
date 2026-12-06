# pystachy: dynamic-any
# A comparison through Any whose attempt fails (other.items on an int) is declined where it was
# made: Gen.tried_back takes back what that compile made, including two instances of one class
# method, Tagged.seen, each retained with size 0. Taking back the second raised KeyError, a crash
# of the compiler. Tagged's specializations for dyn and tuple[dyn, int] exist before the
# comparison, so the back-out is not refused for a class that the attempt makes.
from typing import Any


class Style:
    count = 0

    def __init__(self, fmt):
        self.fmt = fmt

    @classmethod
    def seen(cls) -> int:
        return cls.count


class Tagged(Style):
    pass


class A:
    def __init__(self):
        self.items = [1]

    def __eq__(self, other):
        n = Tagged(other).seen() + Tagged((other, 1)).seen()
        return n == 0 and self.items == other.items


d: Any = 1
print(Tagged(d).fmt, Tagged((d, 1)).fmt)
a: Any = A()
if d == 2:
    # (compiled, so the attempt is declined, but not run: run, it raises AttributeError, where the
    # compiled program raises TypeError, as tests/deviations/dynany_cmp_uncompiled_body.py shows)
    print(a == 1)
print(a == A())
