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



def other(t: T) -> type[KeyError]:
    return KeyError


def f(t0: T) -> int:
    x: T = t0
    r = -1
    if isinstance(x, P):
        try:
            try:
                raise ValueError("v")
            except other(x := ts[2]):
                pass
            finally:  # (on the way out of the exception that no clause caught)
                r = poke(x)
        except ValueError:
            pass
    return r


print(f(P(0)), [t.a for t in ts])
