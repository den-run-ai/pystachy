class Shape:
    sides = 0
    def describe(self) -> str:
        return f"{type(self).__name__} with {self.sides} sides"

class Tri(Shape):
    sides = 3

class Sq(Shape):
    sides = 4

print([s.describe() for s in [Shape(), Tri(), Sq()]])
