# pystachy: dynamic-any
# A bytearray's join and extend of values held in Any, and its join of typed items that are no
# bytes-like objects: CPython's results and errors, which name the item or value's type (#2235).
from typing import Any


def extend(b: bytearray, x: Any) -> None:
    try:
        b.extend(x)
        print("extend", b)
    except (TypeError, ValueError) as e:
        print("extend", type(e).__name__, e, b)


def join(sep: bytearray, x: Any) -> None:
    try:
        print("join", sep.join(x))
    except TypeError as e:
        print("join", type(e).__name__, e)


sources: list[Any] = [[1, 2], (3,), {4: 5}, "", "ab", 5, None, 2.5, [256], bytearray(b"cd"), range(2)]
for s in sources:
    extend(bytearray(b"z"), s)

held: Any = bytearray(b"ab")
mine = bytearray(b"x")
mine.extend(held)
print(mine, held)

parts: list[Any] = [[bytearray(b"a"), bytearray(b"b")], [bytearray(b"a"), 3], [None], ["s"], [], (bytearray(b"q"),)]
for p in parts:
    join(bytearray(b","), p)

try:
    print(bytearray(b"-").join([1, 2]))
except TypeError as e:
    print("typed", e)
try:
    print(bytearray(b"-").join(["s", "t"]))
except TypeError as e:
    print("typed", e)
print(bytearray(b"-").join([b"a", b"b"]), bytearray(b"-").join([bytearray(b"c"), bytearray(b"d")]))
