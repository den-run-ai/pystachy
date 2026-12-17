import tomllib

class Vec:
    def __init__(self, x: float, y: float) -> None:
        self.x = x
        self.y = y
    def __add__(self, o: "Vec") -> "Vec":
        return Vec(self.x + o.x, self.y + o.y)
    def norm2(self) -> float:
        return self.x * self.x + self.y * self.y
    def __repr__(self) -> str:
        return f"Vec({self.x}, {self.y})"
class Counter:
    count = 0
    def __init__(self) -> None:
        Counter.count += 1
        self.id = Counter.count
vs = [Vec(i, i + 1.0) for i in range(3)]
s = vs[0]
for v in vs[1:]:
    s = s + v
cs = [Counter() for _ in range(3)]
print(s, s.norm2(), [c.id for c in cs], Counter.count, str({"x": s.x}))
