# An IntEnum member passed to an int parameter of an exception class's __init__, or an int
# passed to a float one: the field holds the argument itself, and str() and repr() of the
# exception show it as CPython does.
import enum


class Code(enum.IntEnum):
    OK = 0
    BAD = 2


class Failed(ValueError):
    def __init__(self, code: int) -> None:
        self.code = code


class Kept(Exception):
    def __init__(self, code: int, why: str) -> None:
        super().__init__(code, why)
        self.code = code


e = Failed(Code.BAD)
print(e.code, repr(e.code), type(e.code).__name__, e.code == 2, str(e), repr(e))
try:
    raise Failed(Code.OK)
except Failed as x:
    print("caught", repr(x.code), x.code + 1)
k = Kept(Code.BAD, "no")
print(k.code is Code.BAD, str(k), repr(k))
print(Failed(3).code, repr(Failed(4)))


class Ratio(Exception):
    def __init__(self, x: float) -> None:
        super().__init__(x)
        self.x = x


print(repr(Ratio(3).x), str(Ratio(3)), repr(Ratio(2.5)), repr(Ratio(True).x))
