# A chained assignment in a class body (a = b = v) of a constant or a name binds each target to
# the one value, in order: constants, None that subclasses bind again, and a method under two
# more names, which call it through the class, an object and a subclass.
class Tol:
    tol = rel = 0
    lo = hi = "x"
    first = last = None

    def plus(self, other: int) -> int:
        return other + 1

    __add__ = __radd__ = plus


class Wide(Tol):
    first = 1.5


t = Tol()
print(Tol.tol, Tol.rel, t.lo + t.hi, Tol.first, Tol.last, Wide.first, Wide().last)
print(t + 1, 2 + t, Wide() + 3, Tol.__add__(t, 4), t.plus(5))
Tol.tol = 3
print(Tol.tol, Tol.rel, t.tol)
