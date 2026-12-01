# pystachy: dynamic-any
# pystachy: python-int
"""A tracking module of promoting ints that an identity-inert module calls."""
from typing import Any

REPLACEMENT: list[Any] = ["text"]


def widen(x, replace: bool):
    # (x holds the caller's number, or an Any value: a dynamic slot from its first store)
    if replace:
        x = REPLACEMENT[0]
    return x


WIDE = widen(10**30, False)


def keep(x: int, times: int) -> list[Any]:
    # (x, annotated int in this module: a promoting int, whose companion the caller did not pass)
    a: Any = x
    b: Any = x
    y: Any = x * times
    return [a, a is b, y, y is y]
