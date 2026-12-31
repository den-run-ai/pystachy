# A parameter annotated int or str whose default is an enum member (IntEnum, StrEnum, IntFlag)
# keeps that member itself, as CPython keeps it: in a function, a method and an __init__, whose
# field then holds it; a given int or str argument still takes its own type
from enum import IntEnum, IntFlag, StrEnum


class Pri(IntEnum):
    LO = 1
    HI = 2


class Color(StrEnum):
    RED = "red"


class Perm(IntFlag):
    R = 4


def task(name: str, pri: int = Pri.LO) -> str:
    return f"{name}:{pri}:{pri == 1}:{type(pri).__name__}:{pri + 1}:{pri is Pri.LO}"


def paint(c: str = Color.RED) -> str:
    return f"{c} {c.upper()} {type(c).__name__} {c == 'red'} {c is Color.RED}"


class Job:
    def __init__(self, pri: int = Pri.HI, perm: int = Perm.R) -> None:
        self.pri = pri
        self.perm = perm

    def bump(self, by: int = Pri.LO) -> int:
        return self.pri + by


print(task("a"), task("b", Pri.HI), task("c", 3))
print(paint(), paint("blue"))
j = Job()
print(j.pri, repr(j.pri), repr(j.perm), Job(5).pri, j.bump(), j.bump(10), type(j.pri).__name__, j.pri is Pri.HI, j.perm is Perm.R)
