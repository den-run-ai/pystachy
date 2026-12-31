# An int for a float parameter, or a StrEnum member for a str one, of a static or class method: the
# method is compiled for it, as a function's or an ordinary method's is, called as C.m(...),
# obj.m(...) or cls.m(...), inherited too, and for an int default that a call leaves out
from enum import StrEnum


class Shade(StrEnum):
    DARK = "dark"
    LIGHT = "light"


class Calc:
    @staticmethod
    def half(x: float) -> str:
        return f"{x!r} {x / 2!r} {type(x).__name__}"

    @staticmethod
    def scale(x: float = 2, k: float = 1.5) -> str:
        return repr(x * k) + " " + repr(x)

    @classmethod
    def twice(cls, x: float) -> str:
        return cls.__name__ + " " + repr(x + x)

    @classmethod
    def made(cls, x: float = 3) -> str:
        return cls.__name__ + " " + repr(x)

    @classmethod
    def via_cls(cls) -> str:
        return cls.half(4) + " | " + cls.twice(5) + " | " + cls.made()

    @staticmethod
    def level(s: str = Shade.DARK) -> str:
        return repr(s) + " " + s.upper()

    @classmethod
    def tag(cls, s: str, n: float) -> str:
        return f"{s!r} {n!r}"

    def inside(self) -> str:
        return self.half(6) + " | " + Calc.twice(7) + " | " + self.made()


c = Calc()
print(Calc.half(1), "/", c.half(1), "/", Calc.half(1.5))
print(Calc.scale(), "/", Calc.scale(3), "/", Calc.scale(3, 2), "/", c.scale(k=4))
print(Calc.twice(5), "/", c.twice(5), "/", Calc.twice(0.5))
print(Calc.made(), "/", c.made(), "/", Calc.made(9), "/", Calc.made(x=1.25))
print(Calc.via_cls(), "/", c.inside())
print(Calc.level(), "/", Calc.level(Shade.LIGHT), "/", Calc.level("x"), "/", Calc.tag(Shade.LIGHT, True), "/", c.tag("t", 2))


class Base:
    @staticmethod
    def area(r: float) -> str:
        return repr(r * r)

    @classmethod
    def unit(cls, u: float = 1) -> str:
        return cls.__name__ + " " + repr(u)


class Derived(Base):
    pass


print(Derived.area(3), "/", Base.area(3), "/", Derived().area(2), "/", Derived.unit(), "/", Derived.unit(4), "/", Base.unit(2.5))
