class Base:
    def __init__(self) -> None:
        self.k = 1


class Child(Base):
    def __init__(self) -> None:
        self.k = 2


class C:
    def __init__(self) -> None:
        self.a = self.p = 1
        self.b: Base = Base()

    @property
    def p(self) -> int:
        return 0

    @p.setter
    def p(self, v: int) -> None:
        self.b = Child()


c = C()
print(c.a, c.b.k)
