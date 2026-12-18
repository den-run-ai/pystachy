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


def which(t: T) -> type[ValueError]:
    return ValueError


ts = [T(i) for i in range(4)]



def f(t0: T) -> int:
    x: T = t0
    if isinstance(x, P):
        try:
            raise ValueError("v")
        except which(x := ts[2]):
            pass
        return poke(x)  # (after the statement, x is what the clause bound)
    return -1


print(f(P(0)), [t.a for t in ts])
