class Vec:
    def __init__(self, x: int, y: int) -> None:
        self.x, self.y = x, y
    @classmethod
    def zero(cls):
        return cls(0, 0)
    @staticmethod
    def dot(a: "Vec", b: "Vec") -> int:
        return a.x * b.x + a.y * b.y

class Vec3(Vec):
    pass

v = Vec3.zero()
print(type(v).__name__, Vec.dot(Vec(1, 2), Vec(3, 4)))
