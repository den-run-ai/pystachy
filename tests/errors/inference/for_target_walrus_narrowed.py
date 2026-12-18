# error: expected P, got T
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


def f(t0: T) -> int:
    x: T = t0
    d: dict[int, int] = {}
    if isinstance(x, P):
        for d[(x := ts[2]).a] in [7, 8]:
            pass
        return poke(x)  # (x is the T that the loop's target bound)
    return -1


print(f(P(0)), [t.a for t in ts])
