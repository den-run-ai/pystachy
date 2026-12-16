# A generator assigned to a bytearray's slice (#1552): CPython makes the generator (its first
# iterable is evaluated), then evaluates the target and the bounds, checks the step, and only
# then takes the items, one by one, stopping at the first that is not a byte. The slice is
# resolved against the bytearray's length after the items are taken.
from typing import Iterator


def noisy(xs: list[int]) -> Iterator[int]:
    for x in xs:
        print("item", x)
        yield x


def source(xs: list[int]) -> list[int]:
    print("iterable")
    return xs


def bound(k: int) -> int:
    print("bound", k)
    return k


def grow(b: bytearray, xs: list[int]) -> Iterator[int]:
    for x in xs:
        b.append(33)
        yield x


b = bytearray(b"abcde")
b[1:3] = (x for x in [65, 66, 67])
print(b)
b[::2] = (x + 1 for x in [70, 71, 72])
print(b)
b[::-3] = (x for x in [48, 49])
print(b)
b[bound(1):bound(2)] = (x for x in source([90]))
print(b)

c = bytearray(b"abc")
c[1:2] = (x for x in c)
print(c)
c[None:1] = (x for x in [33])
print(c)
c[2:None] = (x for x in [34, 35])
print(c)
k = 1
c[k:] = (65 + i for i in range(k))
print(c)
c[:] = (x for x in b"")
print(c, len(c))


class Box:
    def __init__(self) -> None:
        self.buf = bytearray(b"hello")


bx = Box()
bx.buf[0:1] = (x - 32 for x in b"h")
print(bx.buf)
rows: list[bytearray] = [bytearray(b"xyz")]
rows[0][1:2] = (x for x in b"YY")
print(rows)

d = bytearray(b"abcd")
try:
    d[0:2] = noisy([65, 300, 66])
except ValueError as e:
    print("ValueError:", e)
print(d)
try:
    d[0:2:0] = noisy([65])
except ValueError as e:
    print("ValueError:", e)
try:
    d[::2] = noisy([1, 2, 3])
except ValueError as e:
    print("ValueError:", e)
print(d)
d[::2] = noisy([])
print(d)

e = bytearray(b"ab")
e[1:] = grow(e, [65, 66])
print(e)

none: bytearray | None = None
try:
    none[0:1] = (x for x in source([1]))
except TypeError as err:
    print("TypeError:", err)
