# pystachy: python-int
# pystachy: dynamic-any
# x in t, x not in t and t.index(x) for an Any x and a tuple of promoting ints (#2259): each
# item is x or equals it, a float or a bool of its value too, and one past 64 bits exactly
from typing import Any


def has(x: Any, t: tuple[int, int]) -> bool:
    return x in t


def lacks(x: Any, t: tuple[int, int]) -> bool:
    return x not in t


def index(x: Any, t: tuple[int, int, int]) -> int:
    return t.index(x)


def count(x: Any, t: tuple[int, int, int]) -> int:
    return t.count(x)


big = 2 ** 70
print(has(2, (1, 2)), has(3, (1, 2)), has(big, (1, big)), has(big + 1, (1, big)), has(2.0, (1, 2)), has(True, (1, 2)), has("s", (1, 2)), has(None, (1, 2)))
print(lacks(2, (1, 2)), lacks(3, (1, 2)), lacks(big, (1, big)), lacks(float(big), (big, 1)))
print(index(2, (1, 2, 2)), index(big, (1, 2, big)), index(1.0, (1, 2, 2)))
print(count(2, (1, 2, 2)), count(big, (big, 2, big)), count(5, (1, 2, 2)))
try:
    print(index("s", (1, 2, big)))
except ValueError as e:
    print("ValueError:", e)
