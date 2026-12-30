# A function whose set[T] or frozenset[T] parameter takes an object of a class deriving from
# set or frozenset returns that object itself where it returns the parameter, also through an
# alias, and the class's methods and overrides serve it there, as plain sets pass as they are.
class Tags(set[str]):
    def describe(self) -> str:
        return "tags:" + ",".join(sorted(self))


class Key(frozenset[int]):
    def total(self) -> int:
        return sum(self)


class Counted(set[str]):
    def __len__(self) -> int:
        return 100


def keep(s: set[str]) -> set[str]:
    return s


def grow(s: set[str], x: str) -> set[str]:
    alias = s
    alias.add(x)
    return alias


def frozen(f: frozenset[int]) -> frozenset[int]:
    return f


def size(s: set[str]) -> int:
    return len(s)


t = Tags(["b", "a"])
r = keep(t)
print(r is t, type(r).__name__, r.describe(), len(r))
g = grow(t, "c")
print(g is t, sorted(g), type(g).__name__, g.describe())
k = Key([1, 2])
fk = frozen(k)
print(fk is k, type(fk).__name__, fk.total(), repr(fk))
c = Counted(["x"])
print(size(c), size({"y"}), len(keep(c)), keep(c) is c, type(keep(c)).__name__)
plain = {"p"}
print(keep(plain) is plain, type(keep(plain)).__name__, sorted(grow(plain, "q")))
f = frozenset([5])
print(frozen(f) is f, type(frozen(f)).__name__, sorted(frozen(frozenset([6]))))
