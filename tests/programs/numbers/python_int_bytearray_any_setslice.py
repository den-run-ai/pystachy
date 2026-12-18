# pystachy: dynamic-any
# pystachy: python-int
# In a promoting module, the items assigned to a slice of a bytearray held in Any are checked to
# be bytes before they are narrowed: one past 64 bits raises CPython's ValueError, not an
# OverflowError, and a list of small ints is copied as it is (#2121, #2203 review).
from typing import Any


class Big:
    def __index__(self) -> int:
        return 2**80


def make(s: bytes) -> Any:
    return bytearray(s)


def big():
    yield 65
    yield 2**80
    print("not reached")
    yield 66


def neg():
    yield -(2**70)


def big_any() -> Any:
    return big()


def show(label: str, ba: Any, v: Any) -> None:
    try:
        ba[0:1] = v
        print(label, ba)
    except (ValueError, OverflowError, TypeError) as e:
        print(label, type(e).__name__, e)


def run() -> None:
    ba = make(b"xyz")
    try:
        ba[0:1] = big()
    except (ValueError, OverflowError) as e:
        print("gen", type(e).__name__, e)
    show("anygen", ba, big_any())
    show("neg", ba, neg())
    items = [65, 2**80]
    try:
        ba[0:1] = items
    except (ValueError, OverflowError) as e:
        print("list", type(e).__name__, e)
    show("anylist", ba, [2**80])
    show("obj", ba, [Big()])
    show("ok", ba, (x for x in [2**3, 2**6]))
    small = [65, 66]
    ba[1:2] = small
    print(ba)


run()
