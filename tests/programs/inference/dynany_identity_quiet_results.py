# pystachy: dynamic-any
# A call whose result only arithmetic reads leaves the returned field, global or cell
# without an object until a later read observes it: that read still sees one object.
from typing import Any


class P:
    def __init__(self, n: int, x: float) -> None:
        self.n = n
        self.x = x

    @property
    def doubled(self) -> int:
        return self.n * 2

    def count(self) -> int:
        return self.n


class Q:
    def __init__(self, pad: int, n: int, x: float) -> None:
        self.pad = pad
        self.n = n
        self.x = x


class R:
    def __init__(self, n: int) -> None:
        self._n = n

    @property
    def n(self) -> int:
        return self._n


class Acc:
    def __init__(self) -> None:
        self.total = 0
        self.part = 0.0


G = int("1000000000003")


def same(a: Any, b: Any) -> bool:
    return a is b


def get(p: P) -> int:
    return p.n


def getx(p: P) -> float:
    return p.x


def getg() -> int:
    return G


def bump() -> None:
    global G
    G = G + int("7")


def either(p: P) -> int | float:
    return p.n


def via_property(p: P) -> int:
    return p.doubled


def taken(p: P) -> int:
    try:
        return p.n
    finally:
        p.n = p.n + 1


def union_n(o: P | Q) -> int:
    return o.n


def union_x(o: P | Q) -> float:
    return o.x


def mixed_n(o: P | R) -> int:
    return o.n


def fields() -> None:
    p = P(int("1000000000000"), float("2.5"))
    total = 0
    total += get(p)
    s = get(p) + 1
    t = 2 * get(p)
    f = getx(p) * 2.0
    a = get(p)
    b = get(p)
    print(total, s, t, f, same(a, b), same(a, p.n), same(getx(p), p.x))
    p.n = p.n + int("5")
    total += get(p)
    c = get(p)
    d: Any = p.n
    print(total, same(c, d), same(c, a), c == a + 5)


def methods() -> None:
    p = P(int("2000000000000"), 0.5)
    acc = Acc()
    acc.total += p.count()
    acc.part += getx(p)
    u = p.count()
    print(acc.total, acc.part, same(u, p.n), same(u, p.count()))


def globals_and_cells() -> None:
    total = 0
    total += getg()
    g1 = getg()
    print(total, same(g1, getg()), same(g1, G))
    bump()
    total += getg()
    g2 = getg()
    print(total, same(g2, G), same(g2, g1))
    c = int("3000000000000")

    def inner() -> int:
        return c

    s = inner() + 0
    i1 = inner()
    print(s, same(i1, c), same(i1, inner()))


def special() -> None:
    p = P(int("4000000000000"), 1.0)
    s = via_property(p) + 1
    v = via_property(p)
    print(s, v == p.n * 2)
    s = either(p) + 1
    e = either(p)
    print(s, same(e, p.n), same(e, either(p)))
    q = P(int("5000000000000"), 1.0)
    total = 0
    total += taken(q)
    k = taken(q)
    print(total, k, q.n, same(k, q.n))


def unions() -> None:
    # (each class's read of o.n decides for itself where the caller takes the object)
    p = P(int("6000000000000"), float("6.5"))
    q = Q(0, int("7000000000000"), float("7.5"))
    total = 0
    total += union_n(p)
    total += union_n(q)
    f = union_x(p) + union_x(q)
    print(total, f, same(union_n(p), p.n), same(union_n(p), union_n(p)), same(union_x(p), p.x))
    print(same(union_n(q), q.n), same(union_x(q), union_x(q)))
    seen: Any = p.n
    total += union_n(p)
    print(total, same(union_n(p), seen))
    r = R(int("8000000000000"))
    total = 0
    total += mixed_n(p) + mixed_n(r)
    print(total, same(mixed_n(p), p.n), same(mixed_n(p), mixed_n(p)), same(mixed_n(r), r.n))


fields()
unions()
methods()
globals_and_cells()
special()
