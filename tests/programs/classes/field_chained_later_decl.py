# A chained assignment's attribute target that a later statement of __init__ declares, by an
# annotation or through a property's setter: that statement declares it, as where the chain
# declared only its first target, not one empty list the chain shares (#757)


class P:
    def __init__(self) -> None:
        self.a: list[int] = []
        self.a = self.b = []
        self.b: list[int] = []
        self.a.append(1)


class R:
    def __init__(self) -> None:
        self.x = self.y = []
        self.p = [3]

    @property
    def p(self) -> list[int]:
        return self.y

    @p.setter
    def p(self, v: list[int]) -> None:
        self.y: list[int] = v


p = P()
print(p.a, p.b)
r = R()
r.x.append(1)
print(r.x, r.y, r.p)
