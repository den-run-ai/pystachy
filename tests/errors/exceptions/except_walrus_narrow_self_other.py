# error: 'T' object has no attribute 'n'
# x := x keeps what isinstance() showed of x, but not where another := in the clause's
# expression binds x to a value of its declared class
class T:
    def __init__(self) -> None:
        self.a = 1


class P(T):
    def __init__(self) -> None:
        super().__init__()
        self.n = 5


def which(x: T, y: T) -> type[Exception]:
    return ValueError


def f(x: T) -> int:
    if isinstance(x, P):
        try:
            raise ValueError("v")
        except which(x := T(), x := x):
            return x.n
    return 0


print(f(P()))
