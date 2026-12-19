# (a variable that holds x where isinstance(x, (A, B)) narrowed it, and else a value declared
# A | B: the function is compiled with the narrowing, so that the variable holds the union and
# the helper reads the attribute that only the subclasses have)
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


def getk(v):
    return v.k


def outer(x: Base, u: A | B) -> int:
    if isinstance(x, (A, B)):
        w = x
    else:
        w = u
    return getk(w)


print(outer(A(1), B(3)))
print(outer(Base(5), B(4)))
