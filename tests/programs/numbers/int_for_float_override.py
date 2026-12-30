# An int passed to a float parameter of a method that subclasses override: each override's
# instance takes the int as it is, as CPython passes it (#711)
class Shape:
    def scaled(self, k: float) -> float:
        return k


class Square(Shape):
    def scaled(self, k: float) -> float:
        return k * 4


def total(s: Shape) -> float:
    return s.scaled(2)


print(total(Square()))
