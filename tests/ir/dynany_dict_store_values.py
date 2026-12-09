# pystachy: dynamic-any
# A store into a dict of ints or floats keeps the number without its object, so it boxes no value
# (#1986); a dict of Any values and a list's identity companion keep the box of the object read.
from typing import Any


def numbers(d: dict[int, int], k: int, v: int) -> None:
    d[k] = v


def floats(d: dict[int, float] | None, k: int, v: float) -> None:
    if d is not None:
        d[k] = v


def values(d: dict[str, Any], v: int) -> None:
    d["a"] = v


def items(xs: list[int], v: int) -> None:
    xs[0] = v
