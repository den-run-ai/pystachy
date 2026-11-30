# pystachy: dynamic-any
# A list that keys() gives through Any is the list d.update(m), d |= m and dict(m) iterate, as
# CPython's PyMapping_Keys returns an exact list itself: m[k] changing it changes the keys still
# to come. Keys of another type, a tuple's, are all taken first.
from typing import Any


class Clearing:
    def __init__(self) -> None:
        self.ks: list[Any] = ["a", "b"]

    def keys(self) -> Any:
        return self.ks

    def __getitem__(self, k: Any) -> Any:
        print("getitem", k)
        self.ks.clear()
        return 1


class Growing:
    def __init__(self) -> None:
        self.ks: list[Any] = ["a"]

    def keys(self) -> Any:
        return self.ks

    def __getitem__(self, k: Any) -> Any:
        print("getitem", k)
        if len(self.ks) < 3:
            self.ks.append(k + "x")
        return len(self.ks)


class Ints:
    def __init__(self) -> None:
        self.ks: list[int] = [1, 2]

    def keys(self) -> Any:
        return self.ks

    def __getitem__(self, k: Any) -> Any:
        print("getitem", k)
        self.ks.clear()
        return 4


class Tupled:
    def __init__(self) -> None:
        self.ks: list[Any] = ["a", "b"]

    def keys(self) -> Any:
        return tuple(self.ks)

    def __getitem__(self, k: Any) -> Any:
        print("getitem", k)
        self.ks.clear()
        return 3


class Empty:
    def keys(self) -> Any:
        return []


def merge(m: Any) -> None:
    d: Any = {}
    d.update(m)
    print(d)


def union(m: Any) -> None:
    d: Any = {"z": 0}
    d |= m
    print(d)


def build(m: Any) -> None:
    print(dict(m))


for f in [merge, union, build]:
    f(Clearing())
    f(Growing())
    f(Ints())
    f(Tupled())
    f(Empty())
