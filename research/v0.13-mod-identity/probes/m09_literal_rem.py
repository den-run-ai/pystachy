# pystachy: dynamic-any
from typing import Any


def literal_rem(m: int) -> int:
    return 10000000000 % m


m = 1 << 50
a: Any = literal_rem(m)
b: Any = literal_rem(m)
c: Any = 10000000000
print(a is b, a is c)
