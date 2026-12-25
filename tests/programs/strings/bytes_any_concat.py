# pystachy: dynamic-any
# A typed bytes on the right of + and += of an Any value, which no Any value holds: a bytearray's
# method takes it, a list's += extends the list by its ints (the same object), and every other
# builtin value raises CPython's TypeError, which names both types (#2235).
from typing import Any


def with_bytes(label: str, b: Any) -> None:
    try:
        print(label, b + b"cd")
    except TypeError as e:
        print(label, "TypeError", e)
    try:
        b += b"cd"
        print(label, b)
    except TypeError as e:
        print(label, "TypeError", e)


values: list[Any] = [bytearray(b"ab"), "s", (1,), [1], 1, True, None, 2.5, {1: 2}, {1}, frozenset([1]), len, int]
for v in values:
    with_bytes(type(v).__name__, v)

l: Any = [1]
m = l
l += b"ab"
print(l is m, m)


def fresh(n: int) -> bytes:
    # a bytes made at run time, not a constant
    return bytes([65 + n, 66 + n]) * (n + 1)


grow: Any = [0]
keep = grow
for k in range(4):
    grow += fresh(k)
print(grow is keep, len(keep), keep[-1])
joined: Any = bytearray(b"")
for k in range(4):
    joined = joined + fresh(k)
    joined += fresh(k)
print(joined)
