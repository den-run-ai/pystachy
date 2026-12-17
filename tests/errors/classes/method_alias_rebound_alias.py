# error: cannot infer the type of class attribute 'g'; annotate it (g: T = ...)
# The class body binds g again after g = f: g is 42, not the method (CPython).
class C:
    def f(self) -> int:
        return 1

    g = f
    g = 42


print(C().g == 42)
