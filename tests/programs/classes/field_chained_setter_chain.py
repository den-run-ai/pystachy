# The same where the store whose setter makes the chained assignment is a target of a chained
# assignment of __init__: the statements after that one declare the setter chain's target (#757)


class Q:
    def __init__(self) -> None:
        self.a: list[int] = []
        self.p = self.c = [0]
        self.b: list[int] = [3]
        self.c.append(2)

    @property
    def p(self) -> list[int]:
        return self.a

    @p.setter
    def p(self, v: list[int]) -> None:
        self.a = self.b = []


y = Q()
print(y.a, y.b, y.c)
