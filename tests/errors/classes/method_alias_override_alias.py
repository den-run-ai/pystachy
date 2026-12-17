# error: defining '__rmul__' again in a class deriving from 'V', whose body binds __rmul__ = __mul__, is not supported
# (CPython looks up __mul__ by its own name: w * 2.0 calls V.__mul__, 2.0 * w calls W.__rmul__)
class V:
    def __init__(self, x: float) -> None:
        self.x = x

    def __mul__(self, k: float) -> "V":
        return V(self.x * k)

    __rmul__ = __mul__

    def scale(self, k: float) -> "V":
        return V(self.x * k * 10)

    grow = scale


class W(V):
    def __rmul__(self, k: float) -> "V":
        return V(-self.x * k)


v = V(2.0)
w = W(3.0)
print((v * 3.0).x, (3.0 * v).x, (w * 2.0).x, (2.0 * w).x, v.grow(1.5).x, w.grow(1.0).x)
print(v.__rmul__(4.0).x)
