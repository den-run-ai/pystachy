# dict(c) of a Counter or a defaultdict, which are dicts to CPython: it copies the items the
# object holds, and calls neither keys() nor __getitem__, which a class derived from them may
# define (dict_merge takes a dict that iterates as a dict does by its items). An object whose
# __init__ never ran holds none. An OrderedDict has its own iterator, so CPython copies it by
# its keys() and __getitem__, and a class derived from it has those called. None raises
# TypeError. The copy hashes and compares no key: it has each key's hash. A class derived from
# Counter that defines __iter__ stays rejected (tests/errors/library/lib_collections_dict_of_iter.py).
from collections import Counter, OrderedDict, defaultdict


class Loud(Counter[str]):
    def __getitem__(self, k: str) -> int:
        print("getitem", k)
        return 100

    def keys(self) -> list[str]:
        print("keys")
        return ["no"]


class Unmade(Counter[str]):
    def __init__(self) -> None:
        self.note = "Counter.__init__ did not run"


class Shout(defaultdict[str, int]):
    def __init__(self, extra: int) -> None:
        super().__init__(int)
        self.extra = extra

    def keys(self) -> list[str]:
        return ["only"]

    def __getitem__(self, k: str) -> int:
        return -1


class Ordered(OrderedDict[str, int]):
    def keys(self) -> list[str]:
        print("ordered keys")
        return ["z"]

    def __getitem__(self, k: str) -> int:
        print("ordered getitem", k)
        return 7


def copy_of(c: Counter[str]) -> dict[str, int]:
    # (of a Counter, or of an object of a class derived from it)
    return dict(c)


def maybe(flag: bool) -> Counter[str] | None:
    return Counter(["q"]) if flag else None


loud = Loud()
loud.update(["a", "b", "a"])
print(dict(loud), copy_of(loud))
print(dict(Unmade()), copy_of(Unmade()))
shout = Shout(3)
shout["a"] = 1
shout["b"] = 2
print(dict(shout), shout.extra, len(shout))
o = Ordered()
o["real"] = 1
print(dict(o))
plain = Counter("abca")
print(dict(plain), copy_of(plain), dict(defaultdict(list, {"k": [1]})))
for flag in [True, False]:
    try:
        print(dict(maybe(flag)))
    except TypeError as error:
        print("TypeError", error)
d = dict(plain)
d["a"] = 50
print(plain["a"], d["a"], type(d).__name__)


class Key:
    # a key whose hash and comparison show when they run: two of the three share a hash
    def __init__(self, n: int) -> None:
        self.n = n

    def __hash__(self) -> int:
        print("hash", self.n)
        return self.n % 2

    def __eq__(self, other: object) -> bool:
        print("eq", self.n)
        return isinstance(other, Key) and other.n == self.n


keyed: Counter[Key] = Counter()
for key in [Key(1), Key(2), Key(3)]:
    keyed[key] += 1
print("copying")
copied = dict(keyed)
print(len(copied), sorted(k.n for k in copied))
