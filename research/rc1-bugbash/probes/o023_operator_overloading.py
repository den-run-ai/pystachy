class V:
    def __init__(self, x: int, y: int) -> None:
        self.x, self.y = x, y
    def __add__(self, o: "V") -> "V":
        return V(self.x + o.x, self.y + o.y)
    def __mul__(self, k: int) -> "V":
        return V(self.x * k, self.y * k)
    def __rmul__(self, k: int) -> "V":
        return self * k
    def __eq__(self, o: object) -> bool:
        return isinstance(o, V) and (self.x, self.y) == (o.x, o.y)
    def __repr__(self) -> str:
        return f"V({self.x}, {self.y})"

print(V(1, 2) + V(3, 4), V(1, 2) * 3, 2 * V(1, 1), V(1, 1) == V(1, 1), V(1, 1) != V(1, 2))
