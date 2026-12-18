# pystachy: dynamic-any
# pystachy: python-int
# In a promoting module, the index and the byte of an item of a bytearray held in Any are checked
# before they are narrowed: an index past 64 bits raises CPython's IndexError, which names the
# index's type, and a byte past them its ValueError, not an OverflowError (#2121, #2203 review).
from typing import Any


class Big:
    def __index__(self) -> int:
        return 2 ** 80


class Neg:
    def __index__(self) -> int:
        return -(2 ** 80)


def item(ba: Any, v: Any) -> None:
    try:
        ba[0] = v
        print("set", ba)
    except (ValueError, OverflowError) as e:
        print(type(e).__name__, e, ba)


def index(ba: Any, i: Any) -> None:
    for op in ["get", "set", "del"]:
        try:
            if op == "get":
                print(ba[i])
            elif op == "set":
                ba[i] = 65
            else:
                del ba[i]
            print(op, ba)
        except (IndexError, OverflowError) as e:
            print(op, type(e).__name__, e, ba)


item(bytearray(b"xyz"), Big())
item(bytearray(b"xyz"), Neg())
item(bytearray(b"xyz"), 2 ** 80)
item(bytearray(b"xyz"), -(2 ** 80))
item(bytearray(b"xyz"), 66)
index(bytearray(b"xyz"), Big())
index(bytearray(b"xyz"), 2 ** 80)
index(bytearray(b"xyz"), Neg())
index(bytearray(b"xyz"), -1)
