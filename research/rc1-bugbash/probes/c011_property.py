class Temp:
    def __init__(self, c: float) -> None:
        self._c = c
    @property
    def f(self) -> float:
        return self._c * 9 / 5 + 32
    @f.setter
    def f(self, v: float) -> None:
        self._c = (v - 32) * 5 / 9

t = Temp(100)
print(t.f)
t.f = 32
print(t._c)
