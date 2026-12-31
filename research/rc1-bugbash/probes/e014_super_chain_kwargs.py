class A:
    def __init__(self, **kw: int) -> None:
        self.a = kw.get("a", 0)

class B(A):
    def __init__(self, b: int, **kw: int) -> None:
        super().__init__(**kw)
        self.b = b

x = B(2, a=1)
print(x.a, x.b, B(3).a)
