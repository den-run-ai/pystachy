# pystachy: dynamic-any
# issubclass() of an enum class named as its first argument and an Any value, alone or in a
# tuple, as its second: read as it is for other classes, the value after the class, and a
# tuple's items in order up to the first the class derives from (#1959)
from enum import Enum, IntEnum
from typing import Any


class P:
    pass


class Q(P):
    pass


class Color(Enum):
    RED = 1


class Num(IntEnum):
    ONE = 1


def held(x: Any, why: str) -> Any:
    print("read", why)
    return x


k: Any = P
e: Any = Color
base: Any = Enum
o: Any = object
i: Any = int
n: Any = 3
print(issubclass(Color, k), issubclass(Color, (k, P)), issubclass(Color, (k, e)))
print(issubclass(Color, e), issubclass(Color, base), issubclass(Color, o))
print(issubclass(Num, i), issubclass(Color, i), issubclass(Num, e), issubclass(Num, base))
print(issubclass(Color, held(k, "k")), issubclass(Color, (held(e, "e"), held(n, "n"))))
print(issubclass(Q, k), issubclass(Q, (k, e)))
try:
    print(issubclass(Color, n))
except TypeError as x:
    print("TypeError", x)
try:
    print(issubclass(Color, (k, n)))
except TypeError as x:
    print("TypeError", x)
