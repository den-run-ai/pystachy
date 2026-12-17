# error: defining '__mul__' again in a class deriving from 'V', whose body binds __rmul__ = __mul__, is not supported
# (CPython looks up __rmul__ by its own name: 2.0 * w calls V.__mul__, w * 2.0 calls W.__mul__)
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
    def __mul__(self, k: float) -> "V":
        return V(-self.x * k)


v = V(2.0)
w = W(3.0)
print((v * 3.0).x, (3.0 * v).x, (w * 2.0).x, (2.0 * w).x, v.grow(1.5).x, w.grow(1.0).x)
print(v.__rmul__(4.0).x)
