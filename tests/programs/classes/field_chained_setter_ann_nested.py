class Base:
    def __init__(self) -> None:
        self.k = 1


class Child(Base):
    def __init__(self) -> None:
        self.k = 2


class D:
    def __init__(self) -> None:
        self.q = 1
        self.b: Base = Base()

    @property
    def q(self) -> int:
        return 0

    @q.setter
    def q(self, v: int) -> None:
        self.a = self.p = v

    @property
    def p(self) -> int:
        return 0

    @p.setter
    def p(self, v: int) -> None:
        self.b = Child()


d = D()
print(d.a, d.b.k)
