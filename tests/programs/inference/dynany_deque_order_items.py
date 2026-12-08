# pystachy: dynamic-any
# Orderings through Any of deques of other item types: CPython's deque orders their items as a
# list's, each pair by its own methods, an int against a float or a str (#1950)
from collections import deque
from typing import Any


class P:
    def __lt__(self, other: Any) -> bool:
        print("P.lt")
        return True


def main() -> None:
    w: Any = deque([1, 5])
    v: Any = deque([1.5])
    x: Any = deque(["z"])
    y: Any = deque([1, 2])
    z: Any = deque([P()])
    print(w < v, v > w, w <= v, v >= w, y < w, w > y)
    try:
        print(w < x)
    except TypeError as e:
        print("TypeError", e)
    try:
        print(x >= w)
    except TypeError as e:
        print("TypeError", e)
    try:
        print(z > deque([3]))
    except TypeError as e:
        print("TypeError", e)
    s: Any = deque([2])
    print(s > z)


main()
