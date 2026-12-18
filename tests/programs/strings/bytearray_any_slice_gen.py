# pystachy: dynamic-any
# A generator assigned to a slice of a bytearray or a list held in Any: each item taken as
# CPython takes it, a bytearray checking each to be a byte
from typing import Any
def pick(n: int) -> Any:
    if n == 0:
        return bytearray(b"abcd")
    return [1, 2, 3, 4]
a = pick(0)
a[0:2] = (x for x in [65, 66])
print(a)
a[1:3] = (int(s) for s in ["70", "71"])
print(a)
l = pick(1)
l[0:2] = (x + 6 for x in [1, 2])
print(l)
try:
    a[0:1] = (x for x in [300])
except ValueError as e:
    print("ValueError", e)
print(a)
a[::2] = (y for y in [97, 98])
print(a)
