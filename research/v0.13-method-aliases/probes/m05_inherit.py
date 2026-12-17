class V:
    def __init__(self, x: float):
        self.x = x

    def __mul__(self, k: float) -> "V":
        return V(self.x * k)

    __rmul__ = __mul__


class V2(V):
    pass


a = V2(3.0) * 2.0
b = 2.0 * V2(3.0)
print(type(a).__name__, a.x, type(b).__name__, b.x)
