# A chained assignment in __init__ whose later target is a property: its setter stores the value,
# and the earlier target is a field (#757)
class C:
    def __init__(self) -> None:
        self.a = self.b = 3

    @property
    def b(self) -> int:
        return self._b * 10

    @b.setter
    def b(self, v: int) -> None:
        self._b = v


c = C()
print(c.a, c.b)
