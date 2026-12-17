def make(n: int):
    def inner(self: object) -> int:
        return n
    return inner
class C:
    f = make(1)
class D(C):
    f = make(2)
print(C().f(), D().f(), C.f(C()), [c.f() for c in [C(), D()]])
