# dict(m) of a mapping object reads m.keys() before any m[key], as CPython's dict_merge does
# (PyMapping_Keys): the keys of a list that keys() returns are read from that list as it is
# while the items are read, and those of any other result from a new list of what it gives when
# iterated, so an m[key] that changes what keys() gave neither adds a key nor raises
# RuntimeError. An object that keys() returns is asked for its iterator once, and for no length.
# None raises CPython's TypeError, as m or as what keys() returns.
from collections.abc import Mapping
from typing import Iterator


class Yielded:
    # keys() a generator over a list that __getitem__ grows
    def __init__(self) -> None:
        self.ks: list[str] = ["a", "b"]

    def keys(self) -> Iterator[str]:
        for k in self.ks:
            print("yield", k)
            yield k

    def __getitem__(self, k: str) -> int:
        print("getitem", k)
        if k == "a":
            self.ks.append("z")
        return len(self.ks)


print(dict(Yielded()))


class Listed:
    # keys() the object's own list, which CPython reads as it grows
    def __init__(self) -> None:
        self.ks: list[str] = ["a", "b"]

    def keys(self) -> list[str]:
        return self.ks

    def __getitem__(self, k: str) -> int:
        if len(self.ks) < 4:
            self.ks.append(k + k)
        return len(self.ks)


print(dict(Listed()))


class InSet:
    # keys() a set that __getitem__ grows
    def __init__(self) -> None:
        self.s: set[str] = {"a"}

    def keys(self) -> set[str]:
        return self.s

    def __getitem__(self, k: str) -> int:
        self.s.add(k + "x")
        return len(self.s)


print(dict(InSet()))


class InDict:
    # keys() the object's own dict, which __getitem__ inserts into
    def __init__(self) -> None:
        self.d: dict[str, int] = {"a": 1}

    def keys(self) -> dict[str, int]:
        return self.d

    def __getitem__(self, k: str) -> int:
        self.d[k + "x"] = 5
        return len(self.d)


print(dict(InDict()))


class Grows:
    def __init__(self) -> None:
        self.grow: list[str] = ["a", "b"]

    def __getitem__(self, k: str) -> int:
        if len(self.grow) < 5:
            self.grow.append(k + "!")
        return len(self.grow)


class ByTuple(Grows):
    def keys(self) -> tuple[str, ...]:
        return tuple(self.grow)


class ByStr(Grows):
    def keys(self) -> str:
        return "xy"


class ByFrozen(Grows):
    def keys(self) -> frozenset[str]:
        return frozenset(["only"])


class ByIterator(Grows):
    def keys(self) -> Iterator[str]:
        return iter(self.grow)


print(dict(ByTuple()), dict(ByStr()), dict(ByFrozen()), dict(ByIterator()))


class Names:
    # an object that iterates: asked for its iterator once, and not for its length
    def __init__(self, names: list[str]) -> None:
        self.names = names

    def __len__(self) -> int:
        print("len asked")
        return 99

    def __iter__(self) -> Iterator[str]:
        print("iter asked")
        return iter(list(self.names))


class Spelled:
    def __iter__(self) -> Iterator[str]:
        print("first")
        yield "g1"
        print("second")
        yield "g2"


class ByObject:
    def __init__(self, n: int) -> None:
        self.n = n
        self.names = ["p", "q"]

    def keys(self) -> Names:
        return Names(self.names)

    def __getitem__(self, k: str) -> int:
        print("getitem", k)
        self.names.append("late")
        return self.n


class Maybe:
    def __init__(self, n: int) -> None:
        self.n = n

    def keys(self) -> Spelled | None:
        return Spelled() if self.n else None

    def __getitem__(self, k: str) -> int:
        print("getitem", k)
        return self.n


print(dict(ByObject(2)))
print(dict(Maybe(4)))
try:
    print(dict(Maybe(0)))
except TypeError as error:
    print("TypeError", error)


class Squares(Mapping[int, int]):
    # collections.abc.Mapping's keys(), a view of the object: its __iter__, and no __len__
    def __init__(self, n: int) -> None:
        self.n = n

    def __getitem__(self, k: int) -> int:
        print("getitem", k)
        return k * k

    def __iter__(self) -> Iterator[int]:
        print("iter")
        return iter(range(self.n))

    def __len__(self) -> int:
        print("len")
        return self.n


print(dict(Squares(3)))


def held(flag: bool) -> ByStr | None:
    return ByStr() if flag else None


for flag in [True, False]:
    try:
        print(dict(held(flag)))
    except TypeError as error:
        print("TypeError", error)
