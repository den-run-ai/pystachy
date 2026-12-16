# A subclass whose class attribute holds a function that cannot be bound to its objects (an unbound
# str method, a function taking *args) changes nothing where no object of that subclass is made: a
# read through the base's objects finds the base's value, as in CPython.
from typing import Callable, ClassVar


class Helper:
    def echo(self, x: str) -> str:
        return x + "!"


class Base:
    go: ClassVar[Callable[[str], str]] = Helper().echo


class Sub(Base):
    go: ClassVar[Callable[[str], str]] = str.lower


def run(x: Base) -> str:
    return x.go("ABC")


def total(*xs: int) -> int:
    return len(xs)


class C:
    f: ClassVar[Callable[[int], int]] = abs


class D(C):
    f: ClassVar[Callable[[int], int]] = total


def use(c: C) -> int:
    return c.f(-3)


print(run(Base()), Sub.go("ABC"))
print(use(C()), D.f(-3))
