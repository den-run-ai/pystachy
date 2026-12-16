# pystachy: dynamic-any
# A slice of a bytearray held as an Any value: its bounds converted as CPython's PySlice_Unpack
# converts them (the step's __index__() first, a zero step's ValueError before either bound,
# then start and stop), None where one is left out, and a new bytearray of those bytes (#1552).
from typing import Any


class Ix:
    def __init__(self, n: int, name: str, log: list[str]) -> None:
        self.n = n
        self.name = name
        self.log = log

    def __index__(self) -> int:
        self.log.append(self.name)
        return self.n


xs: list[Any] = [bytearray(b"abcd"), "wxyz"]
print(xs[0][1:3], xs[1][1:3])
a: Any = bytearray(b"hello")
print(a[::2], a[1:], a[-2:], a[:-1], a[::-1], a[4:0:-2], a[10:], a[:])
t: Any = True
print(a[t:], a[:t], a[::t])
log: list[str] = []
print(a[Ix(1, "start", log):Ix(4, "stop", log):Ix(2, "step", log)], log)
lo: Any = None
hi: Any = 3
print(a[lo:hi], a[hi:lo:-1])
b = a[1:3]
b[0] = 65
print(a, b)
try:
    print(a[::0])
except ValueError as e:
    print(e)
log.clear()
try:
    print(a[Ix(1, "start", log)::Ix(0, "step", log)])
except ValueError as e:
    print(e, log)
for bad in [1.5, "x"]:
    w: Any = bad
    try:
        print(a[w:])
    except TypeError as e:
        print(e)
