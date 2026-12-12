# error: 'Base' object has no attribute 'extra'
# A may hold Base. A match does not prove the object has the global A's field.
class Base:
    pass


class A(Base):
    def __init__(self) -> None:
        self.extra = 1


class B(A):
    pass


def check(x: Base, A: type[Base]) -> int:
    if isinstance(x, (A, B)):
        return x.extra
    return 0


print(check(Base(), Base))
