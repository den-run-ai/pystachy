# error: cannot infer the type of class attribute 'g'; annotate it (g: T = ...)
# The class body binds g before g = f: not another name of f only (CPython: c.g == c.f).
class C:
    g = 42

    def f(self) -> int:
        return 1

    g = f


c = C()
print(c.g == c.f, c.g())
