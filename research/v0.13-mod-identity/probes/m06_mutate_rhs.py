# pystachy: dynamic-any
from typing import Any


class Box:
    def __init__(self) -> None:
        self.v = int("1000")


def replace(b: Box) -> int:
    b.v = int("2000")
    junk = [str(i) for i in range(50)]
    return (1 << 40) + len(junk) * 0


b = Box()
old: Any = b.v
r: Any = b.v % replace(b)
print(r, r is old, r is b.v, b.v)

b = Box()
old = b.v
b.v %= replace(b)
print(b.v, b.v is old)

b = Box()
old = b.v
s = range(b.v, replace(b))
print(s.start, s.start is old, b.v)
