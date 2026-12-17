# error: cannot infer the type of class attribute 'f'; annotate it (f: T = ...)
# f = f in a subclass is no other name of the inherited f: CPython reads f from the module (2 1).
def f(self) -> int:
    return 2


class Base:
    def f(self) -> int:
        return 1


class Sub(Base):
    f = f


print(Sub().f(), Base().f())
