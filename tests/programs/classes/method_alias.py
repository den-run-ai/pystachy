# A class-body alias of a method (__rmul__ = __mul__, grow = scale) calls that method,
# also through a base-typed parameter over subclasses that inherit both names.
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
    def describe(self) -> str:
        return "w" + str(self.x)


class X(W):
    pass


def apply(v: V) -> float:
    return (2.0 * v).x + (v * 3.0).x + v.grow(0.5).x


v = V(2.0)
print(apply(v), apply(W(2.0)), apply(X(3.0)), (2.0 * X(1.5)).x, W(4.0).describe())
print(v.__rmul__(4.0).x, v.grow(1.5).x, V.grow(v, 1.0).x)
