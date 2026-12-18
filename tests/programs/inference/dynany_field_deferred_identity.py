# pystachy: dynamic-any
# A field typed by its first compiled store keeps the identity of the number it holds, as an
# annotated field does: is and set membership through Any see the stored object (#118)
from typing import Any


def pick(k):
    return k


class B:
    def __init__(self, x: float) -> None:
        self.v = pick(k=x)


class N:
    def __init__(self, n: int) -> None:
        self.v = pick(k=n)
        self.w = None

    def setw(self, m: int) -> None:
        self.w = pick(k=m)


class T:
    def __init__(self, x):
        self.v = pick(k=x)


x = float("nan")
b = B(x)
a: Any = b.v
c: Any = x
print(a is c, len({a, c}))
n = 10 ** 6 + 7
m = 10 ** 7 + 9
o = N(n)
o.setw(m)
e: Any = o.v
f: Any = n
g: Any = o.w
h: Any = m
print(e is f, g is h)
t = T(x)
i: Any = t.v
print(i is c, len({i, c}))
