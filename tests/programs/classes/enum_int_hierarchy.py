# An IntEnum or StrEnum member passed to an int or str parameter of a method of a hierarchy's
# class, inherited or overridden, and an int passed to a float parameter: the method receives
# the argument itself, as CPython passes it, through each override that the object selects.
import enum


class Month(enum.IntEnum):
    JAN = 1
    FEB = 2


class Color(enum.StrEnum):
    RED = "red"


class Base:
    def next(self, m: int) -> int:
        return m + 1

    def show(self, m: int) -> str:
        return f"{m!r} {type(m).__name__} {isinstance(m, Month)} {m == 1}"

    def same(self, m: int) -> int:
        return m

    def name(self, c: str) -> str:
        return f"{c!r} {c.upper()} {isinstance(c, Color)}"

    def half(self, x: float) -> float:
        return x / 2

    def twice(self) -> int:
        return self.next(Month.FEB) * 2


class Sub(Base):
    pass


class Other(Base):
    def next(self, m: int) -> int:
        return m * 10


print(Sub().next(Month.JAN), Sub().show(Month.FEB), Base().next(Month.FEB), Base().next(5))
objs: list[Base] = [Sub(), Other(), Base()]
print([o.next(Month.FEB) for o in objs], [o.next(3) for o in objs], [o.twice() for o in objs])
print(Other().show(Month.JAN), Sub().show(7))
s = Sub().same(Month.JAN)
print(repr(s), s is Month.JAN, type(s).__name__, Sub().same(4))
print(Sub().name(Color.RED), Sub().name("blue"), Sub().half(3), Sub().half(3.0), repr(Sub().half(True)))
