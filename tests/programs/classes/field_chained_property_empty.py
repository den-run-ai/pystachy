# A chained assignment of one empty list in __init__ whose later target is a property: the setter
# takes the list, so only the annotated field holds it as a field (#757)
class C:
    def __init__(self) -> None:
        self.a: list[int] = []
        self.a = self.b = []
        self.a.append(4)

    @property
    def b(self) -> list[int]:
        return self.a

    @b.setter
    def b(self, v: list[int]) -> None:
        self.a = v


c = C()
c.b.append(5)
print(c.a, c.b, c.a is c.b)

