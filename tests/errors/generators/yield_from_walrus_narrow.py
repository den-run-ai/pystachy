# error: expected P, got T
from typing import Generator


class T:
    def __init__(self, a: int) -> None:
        self.a = a


class P(T):
    def __init__(self, a: int) -> None:
        super().__init__(a)
        self.n = 0


def poke(p: P) -> int:
    p.n = 111111
    return p.n


ts = [T(i) for i in range(4)]


def g(t0: T) -> Generator[int, None, None]:
    x: T = t0
    if isinstance(x, P):
        yield from ((x := t).a for t in ts[2:3])
        yield poke(x)  # (x is the T that the generator expression bound)


print(list(g(P(0))), [t.a for t in ts])
