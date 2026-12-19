# A chained assignment in a property setter that __init__ calls leaves a target to a statement of
# __init__ that runs after the store and declares it, as one of __init__'s own chains does (#757)


class P:
    def __init__(self) -> None:
        self.a: list[int] = []
        self.p = []
        self.b: list[int] = []
        self.a.append(1)

    @property
    def p(self) -> list[int]:
        return self.a

    @p.setter
    def p(self, v: list[int]) -> None:
        self.a = self.b = []


x = P()
print(x.a, x.b)
