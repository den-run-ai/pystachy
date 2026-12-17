# error: field 'g' of 'Sub' conflicts with method 'Base.g': method and field shadowing in an inheritance hierarchy is not supported
# Sub's g = f reads f from the module, not Base's f, though Base binds g = f too (2 1 1).
def f(self) -> int:
    return 2


class Base:
    def f(self) -> int:
        return 1

    g = f


class Sub(Base):
    g = f


print(Sub().g(), Sub().f(), Base().g())
