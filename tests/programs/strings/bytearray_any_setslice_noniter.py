# pystachy: dynamic-any
# None, or an object of a class that cannot be iterated, assigned to a slice of a bytearray held
# in Any raises CPython's "cannot convert" TypeError (#2121, #2203 review).
from typing import Any


class Plain:
    pass


def make(s: bytes) -> Any:
    return bytearray(s)


def maybe(n: int) -> list[int] | None:
    return [65] if n > 0 else None


def none_any() -> Any:
    return None


def run() -> None:
    ba = make(b"xyz")
    try:
        ba[0:1] = None
    except TypeError as e:
        print("TypeError", e)
    try:
        ba[0:1] = maybe(0)
    except TypeError as e:
        print("TypeError", e)
    ba[0:1] = maybe(1)
    print(ba)
    try:
        ba[0:1] = none_any()
    except TypeError as e:
        print("TypeError", e)
    try:
        ba[0:1] = Plain()
    except TypeError as e:
        print("TypeError", e)
    print(ba)


run()
