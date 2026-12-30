# A parameter annotated float whose default is an int or a bool keeps it, as CPython does: a
# literal, a negative one, True, and a module global's int, evaluated where the def runs; a given
# float argument is still a float
N = 3


def scale(x: float = 1) -> str:
    return f"{x!r} {type(x).__name__} {x * 2!r}"


def shift(x: float = -2, flag: float = True) -> str:
    return f"{x!r} {flag!r} {x + flag!r}"


def count(x: float = N) -> str:
    return repr(x)


class Box:
    def __init__(self, w: float = 2) -> None:
        self.w = w

    def area(self, h: float = 3) -> float:
        return self.w * h


print(scale(), scale(2.5), scale(4))
print(shift(), shift(0.5, 1.5))
print(count(), count(0.25))
b = Box()
print(repr(b.w), repr(b.area()), repr(Box(1.5).area(2.0)))
