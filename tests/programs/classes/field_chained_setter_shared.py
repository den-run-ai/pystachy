# Chained targets whose setters store the same field: a repeated property target, and two
# properties whose setters both store _a while one also stores _b, which its scan declares (#2191)
class C:
    def __init__(self, v: int) -> None:
        self.p = self.p = v
        self.n = self.q = v + 1

    @property
    def p(self) -> int:
        return self._a

    @p.setter
    def p(self, v: int) -> None:
        self._a = v

    @property
    def q(self) -> int:
        return self._a + self._b

    @q.setter
    def q(self, v: int) -> None:
        self._a = v
        self._b = v * 10


class D:
    def __init__(self) -> None:
        self.r = self.s = "x"

    @property
    def r(self) -> str:
        return self._c

    @r.setter
    def r(self, v: str) -> None:
        self._c = v

    @property
    def s(self) -> str:
        return self._c + self._d

    @s.setter
    def s(self, v: str) -> None:
        self._c = v + "!"
        self._d = v * 2


c = C(4)
print(c.p, c.q, c.n, c._b)
d = D()
print(d.r, d.s)
