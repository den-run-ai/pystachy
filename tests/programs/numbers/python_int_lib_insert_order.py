# pystachy: python-int
# lib's bytearray and deque take insert()'s index as 64 bits (their modules have no opt-in): past
# them it raises OverflowError after every argument is evaluated, as CPython evaluates both before
# the call converts the index (#2236): item() prints first.
from collections import deque


def item() -> int:
    print("item")
    return 7


b = bytearray(b"ab")
try:
    b.insert(1 << 80, item())
except OverflowError:
    print("overflow")
d: deque[int] = deque([1, 2])
try:
    d.insert(1 << 80, item())
except OverflowError:
    print("overflow")
b.insert(1, item())
d.insert(1, item())
print(b, d)
