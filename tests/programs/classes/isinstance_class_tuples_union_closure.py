# (as isinstance_class_tuples_union_helper.py, read by a nested function)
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


def outer(x: Base, u: A | B) -> int:
    if isinstance(x, (A, B)):
        w = x
    else:
        w = u

    def inner() -> int:
        return w.k

    return inner()


print(outer(A(1), B(3)))
print(outer(Base(5), B(4)))
