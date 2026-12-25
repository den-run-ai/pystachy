# pystachy: dynamic-any
# isinstance() of an Any value with bytes is false, as no Any value holds a bytes: the branch that
# would use the value as a bytes is not compiled, for the type alone, in a tuple or a union of
# types, negated, and in a conditional expression; memoryview and slice likewise (#2235).
from typing import Any


def takes(b: bytes) -> int:
    return len(b)


def as_bytes(x: Any) -> bytes:
    if isinstance(x, bytes):
        return x
    if isinstance(x, bytearray):
        return bytes(x)
    return str(x).encode()


def picked(x: Any) -> bytes:
    return x if isinstance(x, bytes) else b"?"


def size(x: Any) -> int:
    if isinstance(x, (bytes, memoryview)):
        return takes(x)
    if not isinstance(x, bytes | slice):
        return -1
    else:
        return takes(x)


for v in [bytearray(b"ab"), 12, "s", None, (1, 2)]:
    print(as_bytes(v), picked(v), size(v), isinstance(v, bytes), isinstance(v, (slice, bytes)))
