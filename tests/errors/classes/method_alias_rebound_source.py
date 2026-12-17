# error: cannot infer the type of class attribute 'g'; annotate it (g: T = ...)
# The class body binds f again before g = f reads it: g is 42, not the method (CPython).
class C:
    def f(self) -> int:
        return 1

    f = 42
    g = f


print(C().g == 42)
