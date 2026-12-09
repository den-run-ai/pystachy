# pystachy: python-int
# pystachy: dynamic-any
# x in t for a tuple[Any, ...] whose items include an int past 64 bits: compared exactly
from typing import Any


def search(ys: tuple[Any, ...], x: int) -> bool:
    return x in ys


big = 10 ** 30
items: tuple[Any, ...] = (1, "a", big)
print(search(items, big), search(items, 10 ** 30), search(items, 2 ** 80), search(items, 1))
print(big in items, 10 ** 31 in items)
