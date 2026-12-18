# Two isinstance(x, (A, B)) tests in one function, of which only the second is needed: the
# first one's block passes its narrowed y where Base is expected, which declines that narrowing,
# so w is a Base and hash(w) compiles
class Base:
    def __init__(self, n: int) -> None:
        self.n = n


class A(Base):
    def __init__(self, n: int) -> None:
        super().__init__(n)
        self.k = 10


class B(Base):
    def __init__(self, n: int) -> None:
        super().__init__(n)
        self.k = 20


def take(b: Base) -> int:
    return b.n


def f(x: Base, y: Base) -> int:
    w = None
    if isinstance(y, (A, B)):
        w = y
        take(y)
    r = 0
    if isinstance(x, (A, B)):
        r = x.k
    print(hash(w) == hash(y))
    return r


print(f(A(1), B(2)))
