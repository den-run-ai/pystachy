# except f(x := v): binds x where an exception gets to the clause: in that clause, the clauses
# after it and after the statement x is what it bound; a clause before it has not run it
class T:
    def __init__(self, a: int) -> None:
        self.a = a


class P(T):
    def __init__(self, a: int) -> None:
        super().__init__(a)
        self.n = a * 10


ts: list[T] = [T(1), P(2), T(3)]


def which(t: T, kind: type[Exception]) -> type[Exception]:
    print("clause", t.a)
    return kind


def handler(t0: T, u0: T, i: int) -> int:
    x: T = t0
    u: T = u0
    if isinstance(x, P) and isinstance(u, P):
        try:
            raise ValueError("v")
        except which(x := ts[i], ValueError):
            # (x is the T that the clause bound; u is still a P)
            return x.a + u.n + (x.n if isinstance(x, P) else 0)
    return -1


def earlier(t0: T, e: Exception) -> int:
    x: T = t0
    r = 0
    if isinstance(x, P):
        try:
            raise e
        except KeyError:
            r = x.n  # (the clause after this one has not run its expression: x is a P)
        except which(x := ts[0], ValueError):
            r = x.a
        except OSError:
            r = x.a + 100  # (the clause before this one bound x)
        r += x.a  # (a P that the first clause left, or the T that the second bound)
    return r


def after(t0: T) -> int:
    x: T = t0
    if isinstance(x, P):
        try:
            try:
                raise OSError("o")
            except which(x := ts[2], ValueError):
                pass
            finally:
                print("finally", x.a)
        except OSError:
            print("caught", x.a)
        return x.a
    return -1


def none() -> T | None:
    return None


def kind(t: T | None) -> type[ValueError]:
    return ValueError


def optional() -> int:
    # a class's object that was not None: reading it tests None at run time
    x: T | None = ts[0]
    if x is not None:
        try:
            raise ValueError("v")
        except kind(x := none()):
            try:
                return x.a
            except AttributeError as e:
                print("AttributeError:", e)
    return -2


def noint() -> int | None:
    return None


def kind_int(n: int | None) -> type[ValueError]:
    return ValueError


def scalar() -> str:
    # an int that was not None: what the clause bound decides
    x: int | None = 5
    if x is not None:
        try:
            raise ValueError("v")
        except kind_int(x := noint()):
            try:
                return str(x + 1)
            except TypeError as e:
                return "TypeError: " + str(e)
    return "-"


print(handler(P(7), P(8), 0), handler(P(7), P(8), 1), handler(T(7), P(8), 1))
print(earlier(P(4), KeyError("k")), earlier(P(4), ValueError("v")), earlier(P(4), OSError("o")))
print(after(P(5)))
print(optional())
print(scalar())
