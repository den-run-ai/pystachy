# pystachy: dynamic-any
# pystachy: python-int
# bytearray.extend() of an Any iterable, in a module that promotes ints: an item outside
# range(0, 256), past 64 bits too, or an __index__() that gives one, raises CPython's ValueError,
# and the bytearray keeps its bytes.
from typing import Any


class Idx:
    def __init__(self, n: int) -> None:
        self.n = n

    def __index__(self) -> int:
        return self.n


def items(n: int) -> Any:
    return [65, n]


b = bytearray(b"x")
for src in [items(2 ** 80), items(-(2 ** 70)), items(256), items(66), [Idx(2 ** 90)], [Idx(67)]]:
    try:
        b.extend(src)
        print(b)
    except ValueError as e:
        print("ValueError", e, b)
a: Any = bytearray(b"y")
try:
    a.extend([1, 2 ** 64])
except ValueError as e:
    print("ValueError", e)
print(a)
