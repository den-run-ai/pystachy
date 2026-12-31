def make():
    class Point:
        def __init__(self, x: int, y: int) -> None:
            self.x = x
            self.y = y
        def norm1(self) -> int:
            return abs(self.x) + abs(self.y)
    return Point(3, -4)

p = make()
print(p.norm1(), p.x)
