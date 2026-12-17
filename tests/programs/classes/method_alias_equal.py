# A bound method read by its class-body alias (g = f) equals one read by its own name, on the
# same object only, as CPython's bound methods of one function do; also through a subclass.
class C:
    def f(self) -> int:
        return 1

    g = f


class D(C):
    pass


c = C()
e = C()
d = D()
print(c.f == c.g, c.g == c.f, c.g != c.f)
print(c.f == e.g, c.g == e.g)
print(d.f == d.g, d.g == d.f, d.g() + d.f())
