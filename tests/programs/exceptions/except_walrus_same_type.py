# A := in an except clause's expression that binds a name to a variable of the type a test
# narrowed the name to leaves it of that type, so the test's fact holds in the clause and
# after the statement (#2233)
def twice(n: int) -> int:
    return n * 2


def shout(s: str) -> str:
    return s.upper()


def number(n: int | None, r: int) -> None:
    if n is None:
        return
    try:
        raise ValueError("test")
    except (ValueError if (n := r) else TypeError):
        print("clause", twice(n))
    print("after", twice(n))


def text(s: str | None, r: str) -> None:
    if s is None:
        return
    try:
        raise ValueError("test")
    except (ValueError if (s := r) else TypeError):
        print("clause", shout(s))
    print("after", shout(s))


def later(n: int | None, r: int, q: int) -> None:
    # each clause's expression binds it to an int
    if n is None:
        return
    try:
        raise ValueError("test")
    except (TypeError if (n := r) else TypeError):
        print("no")
    except (ValueError if (n := q) else TypeError):
        print("later", twice(n))
    finally:
        print("finally", twice(n))


def itself(n: int | None, r: int) -> None:
    # to itself, then to an int
    if n is None:
        return
    try:
        raise ValueError("test")
    except (ValueError if (n := n) and (n := r) else TypeError):
        print("itself", twice(n))


class T:
    def __init__(self, a: int) -> None:
        self.a = a


class P(T):
    def __init__(self, a: int) -> None:
        super().__init__(a)
        self.n = 0


def poke(p: P) -> int:
    p.n += 111
    return p.n


def subclass(t0: T, p: P) -> int:
    x: T = t0
    if isinstance(x, P):
        try:
            raise ValueError("test")
        except (ValueError if (x := p) else TypeError):
            return poke(x)
    return -1


number(3, 7)
number(None, 7)
text("a", "b")
later(3, 7, 9)
itself(3, 7)
held = P(5)
print(subclass(P(0), held), held.n, subclass(T(1), held))
