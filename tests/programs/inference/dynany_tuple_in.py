# pystachy: dynamic-any
# x in t for a tuple[Any, ...]: each item in turn is x itself (a float's NaN too) or equals it,
# which may run a class's __eq__, stopping at the first that does, as CPython's tuplecontains
from typing import Any


class K:
    def __init__(self, n: int) -> None:
        self.n = n

    def __eq__(self, o: object) -> bool:
        print("K.eq", self.n)
        return False


def search(ys: tuple[Any, ...], x: Any) -> bool:
    return x in ys


nan = float("nan")
k = K(1)
items: tuple[Any, ...] = (1, "b", 2.5, nan, k, None, [1, 2], (3, 4))
print(search(items, 1), search(items, "b"), search(items, 2.5))
print(search(items, nan), search(items, float("nan")))
print(search(items, k))
print(search(items, K(2)))
print(search(items, None), search(items, [1, 2]), search(items, (3, 4)))
print(search(items, True), search(items, 1.0), search(items, "zz"))
print(nan in items, 1 not in items, "b" not in items)
n: int = 7
print(n in items, n in (n,) + items)
e: tuple[Any, ...] = ()
print(1 in e, None in e)
print(search(tuple([1, 2, 3]), 3))
