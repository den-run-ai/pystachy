# dict(m) of a mapping object, collections' defaultdict, Counter and OrderedDict (which derive
# from no dict here) and a class with keys() and __getitem__: CPython copies a Counter or a
# defaultdict by its items and the others by keys() and __getitem__ (lib_collections_dict_of_stored.py,
# _keys.py). An object with __iter__ alone stays rejected (tests/errors/library/lib_collections_dict_of.py).
from collections import Counter, OrderedDict, defaultdict
from typing import Iterator

d: defaultdict[str, int] = defaultdict(int)
d["a"] += 1
d["b"] += 5
print(dict(d), len(dict(d)), dict(d) == {"a": 1, "b": 5})
c: Counter[str] = Counter("abca")
print(dict(c), dict(Counter([1, 1, 2])))
o: OrderedDict[str, list[int]] = OrderedDict()
o["x"] = [1]
o["y"] = []
plain = dict(o)
plain["z"] = [2]
plain["x"].append(9)
print(plain, list(o.keys()), plain["x"] is o["x"], o["x"])
e: defaultdict[int, list[str]] = defaultdict(list)
print(dict(e), dict(e) == {})
e[3].append("s")
print(dict(e))


def copy(m: defaultdict[str, int]) -> dict[str, int]:
    return dict(m)


got = copy(d)
got["a"] = 10
print(got, d["a"])
# a default the copy reads is not made: keys() names only the keys there are
print(len(d), "zz" in dict(d), len(d))


class Squares:
    # a mapping by keys() and __getitem__ alone, which may run code as dict() reads it
    def __init__(self, n: int) -> None:
        self.n = n
        self.reads: list[int] = []

    def keys(self) -> list[int]:
        return list(range(self.n))

    def __getitem__(self, k: int) -> int:
        self.reads.append(k)
        return k * k


s = Squares(4)
print(dict(s), s.reads)


class Lazy:
    # keys() an iterator, and both keys() and __iter__: dict() takes keys()
    def __init__(self) -> None:
        self.log: list[str] = []

    def keys(self) -> Iterator[str]:
        self.log.append("keys")
        return iter(["p", "q"])

    def __iter__(self) -> Iterator[str]:
        self.log.append("iter")
        return iter(["wrong"])

    def __getitem__(self, k: str) -> str:
        self.log.append(k)
        return k.upper()


lazy = Lazy()
print(dict(lazy), lazy.log)


class Failing:
    def keys(self) -> list[str]:
        return ["ok", "bad", "never"]

    def __getitem__(self, k: str) -> int:
        if k == "bad":
            raise KeyError(k)
        return len(k)


try:
    print(dict(Failing()))
except KeyError as error:
    print("KeyError", error)
print(sorted(dict(Counter("hello")).items()))
