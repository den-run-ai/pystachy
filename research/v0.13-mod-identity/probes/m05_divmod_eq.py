# pystachy: dynamic-any
from typing import Any


def check(x: int, m: int) -> None:
    original: Any = x
    remainder: Any = x % m
    pair_remainder: Any = divmod(x, m)[1]
    print((remainder is original) == (pair_remainder is original), remainder is original)


check(int("10000000000"), 1 << 50)
