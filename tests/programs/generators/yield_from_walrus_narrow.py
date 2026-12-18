# yield from a generator expression that binds a narrowed variable with :=: the variable is
# what it bound afterwards, and the other variables keep what was known of them
from typing import Generator


class T:
    def __init__(self, a: int) -> None:
        self.a = a


class P(T):
    def __init__(self, a: int) -> None:
        super().__init__(a)
        self.n = a * 10


ts: list[T] = [T(1), P(2), T(3)]


def rebound(t0: T, u0: T) -> Generator[int, None, None]:
    x: T = t0
    u: T = u0
    if isinstance(x, P) and isinstance(u, P):
        yield x.n
        yield from ((x := t).a for t in ts)
        yield x.a  # (the last T)
        yield u.n  # (u is still a P)
        if isinstance(x, P):
            yield x.n
        else:
            yield -1


def pick(i: int) -> T | None:
    return ts[i] if i < len(ts) else None


def optional(i: int) -> Generator[int, None, None]:
    # a class's object that was not None: reading it tests None at run time
    x: T | None = ts[0]
    if x is not None:
        yield from (0 if (x := pick(j)) is None else 1 for j in range(i, i + 1))
        try:
            yield x.a
        except AttributeError as e:
            print("AttributeError:", e)
            yield -2


def noint() -> int | None:
    return None


def astr() -> int | str:
    return "s"


def scalars() -> Generator[str, None, None]:
    # an int that was not None, and a union's int: what the expression bound decides
    x: int | None = 5
    if x is not None:
        yield from ("n" if (x := noint()) is None else "i" for i in range(1))
        try:
            yield str(x + 1)
        except TypeError as e:
            yield "TypeError: " + str(e)
    u: int | str = 5
    if isinstance(u, int):
        yield from ("i" if isinstance((u := astr()), int) else "s" for i in range(1))
        try:
            yield str(u + 1)
        except TypeError as e:
            yield "TypeError: " + str(e)


print(list(rebound(P(7), P(8))))
print(list(rebound(T(7), P(8))))
print(list(optional(1)))
print(list(optional(5)))
print(list(scalars()))
