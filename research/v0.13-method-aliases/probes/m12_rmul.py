class V:
    def __init__(self, x: float, y: float) -> None:
        self.x = x
        self.y = y

    def __mul__(self, k: float) -> "V":
        return V(self.x * k, self.y * k)

    __rmul__ = __mul__

    def __add__(self, o: "V") -> "V":
        return V(self.x + o.x, self.y + o.y)

    __radd__ = __add__

    def __repr__(self) -> str:
        return f"V({self.x}, {self.y})"


v = V(1.0, 2.0)
print(v * 3.0, 3.0 * v, v + v, 2 * v)
