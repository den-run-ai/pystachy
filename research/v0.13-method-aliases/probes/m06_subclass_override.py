class V:
    def __init__(self, x: float):
        self.x = x

    def __mul__(self, k: float) -> float:
        return self.x * k

    __rmul__ = __mul__


class N(V):
    def __mul__(self, k: float) -> float:
        return -self.x * k


w = N(3.0)
print(w * 2.0, 2.0 * w)
