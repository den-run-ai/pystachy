# pystachy: dynamic-any
# An object of a subclass of a class template (or of a generic class's specialization) is an
# instance of the template, through Any as in typed code: isinstance() and issubclass(type(x)).
from typing import Any, Generic, TypeVar

T = TypeVar("T")


class Box:
    def __init__(self, v):
        self.v = v


class Sub(Box):
    pass


class SubSub(Sub):
    pass


class GBox(Generic[T]):
    def __init__(self, v: T) -> None:
        self.v = v


class IntBox(GBox[int]):
    pass


class Plain:
    def __init__(self, v: int) -> None:
        self.v = v


class PlainSub(Plain):
    pass


def typed(b: Box, s: Sub, ss: SubSub, ib: IntBox, ps: PlainSub) -> None:
    print("typed", isinstance(b, Box), isinstance(s, Box), isinstance(ss, Box), isinstance(ss, Sub),
          isinstance(ib, GBox), isinstance(ps, Plain))


def boxed(name: str, x: Any) -> None:
    print(name, isinstance(x, Box), isinstance(x, Sub), isinstance(x, SubSub), isinstance(x, GBox),
          isinstance(x, IntBox), isinstance(x, Plain), isinstance(x, PlainSub))
    print(name, "tuple", isinstance(x, (int, Box)), isinstance(x, (str, Sub)), isinstance(x, (GBox, Plain)),
          isinstance(x, SubSub | IntBox))
    k = type(x)
    print(name, "type", issubclass(k, Box), issubclass(k, Sub), issubclass(k, SubSub), issubclass(k, GBox),
          issubclass(k, Plain), issubclass(k, (int, Box)), issubclass(k, object))


typed(Box(1), Sub(2), SubSub(3), IntBox(4), PlainSub(5))
boxed("Box", Box(1))
boxed("Sub", Sub("s"))
boxed("SubSub", SubSub(2.5))
boxed("GBox", GBox("g"))
boxed("IntBox", IntBox(4))
boxed("Plain", Plain(5))
boxed("PlainSub", PlainSub(6))
boxed("int", 7)
boxed("None", None)
