def show(self: "C") -> str:
    return "show " + self.name
class C:
    name = "c"
    f = show
class D(C):
    name = "d"
print(C().f(), D().f(), C.f(D()))
C.f = lambda self: "lam " + self.name
print(C().f(), D().f())
