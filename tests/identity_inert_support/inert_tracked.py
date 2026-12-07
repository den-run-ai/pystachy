# pystachy: dynamic-any
"""A tracking module that an identity-inert module imports and calls."""
from typing import Any

LEVEL = 7
LAST: int | None = None
SEEN: list[Any] = []
REPLACEMENT: list[Any] = ["text"]


def widen(x, replace: bool):
    # (x holds the caller's number, or an Any value: a dynamic slot from its first store)
    if replace:
        x = REPLACEMENT[0]
    return x


def keep(x: int | None) -> Any:
    y: Any = x
    SEEN.append(y)
    SEEN.append(x)
    return y


def last() -> list[Any]:
    a: Any = LAST
    b: Any = LAST
    return [a, a is b, SEEN[-1] is SEEN[-2]]
