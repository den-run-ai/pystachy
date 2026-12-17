class C:
    def __init__(self, v: int) -> None:
        self.v = v

    def f(self) -> int:
        return self.v

    g = f


c = C(3)
d = C(3)
print(c.f == c.g, c.f is c.g, c.g == d.g, c.f() + c.g(), C.f is C.g, c.g.__name__)
