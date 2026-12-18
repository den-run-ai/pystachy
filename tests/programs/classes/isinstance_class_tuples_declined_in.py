# Two isinstance(x, (A, B)) tests in one function, of which only the second is needed: the
# first one's block passes its narrowed y where Base is expected, which declines that narrowing,
# so out is a list[Base] and a Base's membership in it compiles
class Base:
    def __init__(self, n: int) -> None:
        self.n = n

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Base) and other.n == self.n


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
    r = 0
    out = []
    if isinstance(y, (A, B)):
        r += take(y)
        out.append(y)
    if isinstance(x, (A, B)):
        r += x.k
    print(Base(2) in out)
    return r


print(f(A(1), B(2)), f(B(3), Base(2)))
