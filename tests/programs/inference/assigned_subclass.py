# A variable declared with a class keeps its type when an assignment gives it an object of a
# derived class, and is taken as that class where it is required: a parameter rebound by a
# narrowing function (item = proper(item)), an annotated local, a loop variable.
class T:
    def name(self) -> str:
        return "t"


class P(T):
    def name(self) -> str:
        return "p"

    def only(self) -> int:
        return 1


class Q(P):
    def name(self) -> str:
        return "q"


class R(T):
    def name(self) -> str:
        return "r"


class Box:
    def __init__(self, p: P) -> None:
        self.p: P = p
        self.ps: list[P] = []
        self.by: dict[str, P] = {}

    def put(self, t: T) -> None:
        t = proper(t)
        self.p = t
        self.ps.append(t)
        self.by[t.name()] = t


def proper(t: T) -> P:
    assert isinstance(t, P)
    return t


def take(p: P) -> str:
    return p.name() + str(p.only())


def either(v: P | R) -> str:
    return v.name()


def rebound(item: T) -> P:
    item = proper(item)
    return item


def argument(item: T) -> str:
    item = proper(item)
    return take(item)


def declared(x: T) -> str:
    y: T = proper(x)
    return take(y)


def both(c: bool, x: T) -> str:
    if c:
        x = proper(Q())
    else:
        x = proper(x)
    return take(x)


def different(c: bool, x: T) -> str:
    # (a Q in one branch and a P in the other: nothing is held after them)
    if c:
        x = Q()
        return take(x)
    x = proper(x)
    return take(x)


def looped(ts: list[T]) -> str:
    out = ""
    for t in ts:
        t = proper(t)
        out += take(t)
    return out


def member(x: T) -> str:
    x = proper(x)
    return either(x)


def tested(x: T) -> str:
    x = proper(x)
    if isinstance(x, Q):
        return "Q" + take(x)
    return take(x)


def displays(x: T) -> list[P]:
    x = proper(x)
    return [x, x]


def absent() -> P:
    x: T = nothing()
    return x


def nothing() -> P:
    return None  # type: ignore[return-value]


def tried(x: T) -> str:
    x = proper(x)
    try:
        return take(x)
    finally:
        print("done", take(x))


def kept(x: T) -> list[T]:
    # (the variable keeps its type: a list of it takes a T)
    x = proper(x)
    xs = [x]
    xs.append(T())
    return xs


b = Box(P())
b.put(Q())
print(b.p.name(), [p.name() for p in b.ps], sorted(b.by))
print(rebound(Q()).name(), argument(P()), declared(Q()))
print(both(True, P()), both(False, P()), different(True, P()), different(False, Q()))
print(looped([P(), Q()]), member(Q()), tested(Q()), tested(P()))
print([p.name() for p in displays(Q())], absent() is None, tried(P()))
print([t.name() for t in kept(Q())])
try:
    rebound(R())
except AssertionError:
    print("not a P")
