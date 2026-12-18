# A := in an except clause's expression that binds a name to itself (x := x) leaves the name
# the value it was, so what isinstance() showed of it still holds in the clause's body, in the
# clauses after it, in finally and after the statement
class T:
    def __init__(self) -> None:
        self.a = 1


class P(T):
    def __init__(self) -> None:
        super().__init__()
        self.n = 5


def which(x: T, cls: type[Exception]) -> type[Exception]:
    return cls


def body(x: T) -> int:
    if isinstance(x, P):
        try:
            raise ValueError("v")
        except which(x := x, ValueError):
            return x.n
    return 0


def later(x: T) -> int:
    if isinstance(x, P):
        try:
            raise KeyError("k")
        except which(x := x, ValueError):
            return -1
        except which(x, KeyError) if x.n > 0 else ValueError:
            return x.n + 1
    return 0


def after(x: T) -> int:
    r = 0
    if isinstance(x, P):
        try:
            raise ValueError("v")
        except which(x := x, ValueError):
            r = 1
        finally:
            r += x.n
        r += x.n
    return r


print(body(P()), body(T()), later(P()), later(T()), after(P()), after(T()))
