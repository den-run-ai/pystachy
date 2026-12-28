# pystachy: dynamic-any
# x in t, x not in t and t.index(x) for an Any x and a tuple whose items may be None (#2259):
# each item is x or equals it, None too. Boxing an item that may be None for the first test
# branches; the search's phi named the block before that branch.
from typing import Any, Optional


def has(x: Any, t: tuple[Optional[str], Optional[int]]) -> bool:
    return x in t


def lacks(x: Any, t: tuple[Optional[str], Optional[int]]) -> bool:
    return x not in t


def index(x: Any, t: tuple[Optional[str], Optional[float], Optional[str]]) -> int:
    return t.index(x)


print(has("a", ("a", 1)), has(None, ("a", None)), has(1, (None, 1)), has(2, ("a", 1)), has(1.0, ("a", 1)), has(True, (None, 1)))
print(lacks("a", ("a", 1)), lacks(None, ("a", 1)), lacks(None, (None, 1)), lacks("b", ("a", None)))
print(index("b", ("a", 2.5, "b")), index(None, ("a", None, None)), index(2.5, (None, 2.5, None)), index(3, ("a", 3.0, "b")))
try:
    print(index(None, ("a", 2.5, "b")))
except ValueError as e:
    print("ValueError:", e)
