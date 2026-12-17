# A class-body alias in a subclass that inherits a class template's __init__ names the
# subclass's method, not the base's method of that name, also in a subclass of that subclass.
class Base:
    def __init__(self, x):
        self.x = x

    def g(self):
        return self.x * 10

    def h(self):
        return -self.x

    def __str__(self):
        return "base"


class Sub(Base):
    def f(self):
        return self.x

    g = f

    def show(self):
        return "sub" + str(self.x)

    __str__ = show

    def __mul__(self, k):
        return Sub(self.x * k + 1)

    __rmul__ = __mul__


class Leaf(Sub):
    def k(self):
        return self.x + 1

    h = k


def call(b: Base) -> int:
    return b.g() + b.h()


for o in [Base(2), Sub(3), Leaf(4)]:
    print(type(o).__name__, o.g(), o.h(), str(o))
print(call(Base(1)), call(Sub(1)), call(Leaf(1)))
s = Sub(2.5)
print(s.g(), s.f(), s, 3 * Sub(2), Sub(2) * 3)
