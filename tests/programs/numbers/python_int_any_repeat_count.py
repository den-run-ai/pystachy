# pystachy: dynamic-any
# pystachy: python-int
# In a promoting module, an object held in Any whose __index__() is past 64 bits: as a repeat
# count, CPython's OverflowError names the object's own type (PyNumber_AsSsize_t); as a
# bytearray's slice bound it is clamped, as a slice index is (#1395, #1552).
from typing import Any


class Big:
    def __index__(self) -> int:
        return 2 ** 70


class Low:
    def __index__(self) -> int:
        return -(2 ** 70)


big: Any = Big()
low: Any = Low()
for count in [big, low]:
    try:
        print([0] * count)
    except OverflowError as e:
        print("OverflowError", e)
    try:
        print(count * "ab")
    except OverflowError as e:
        print("OverflowError", e)
xs: Any = [1]
try:
    xs *= big
except OverflowError as e:
    print("OverflowError", e)
print(xs)
a: Any = bytearray(b"hello")
print(a[low:big], a[1:big], a[low:2], a[big:low:-1], a[::low])
wide: Any = 2 ** 70
try:
    print([0] * wide)
except OverflowError as e:
    print("OverflowError", e)
