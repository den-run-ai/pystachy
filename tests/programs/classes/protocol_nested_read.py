# A protocol read of a method that an object of a nested class lacks: the AttributeError names the
# class by its __name__ (Missing, not Outer.Missing), as CPython's does
from typing import Callable, Protocol


class P(Protocol):
    def f(self) -> int: ...


def one() -> int:
    return 1


class Outer:
    class Base:
        pass

    class Missing(Base):
        pass

    class Getter(Base):
        @property
        def f(self) -> Callable[[], int]:
            print("getter")
            return one

    class Field(Base):
        def __init__(self, present: bool) -> None:
            if present:
                self.f: Callable[[], int] = one


def read(p: P) -> None:
    try:
        saved = p.f
        print("read")
    except AttributeError as e:
        print(e)


def as_base(value: Outer.Base) -> None:
    read(value)


as_base(Outer.Base())
as_base(Outer.Missing())
as_base(Outer.Getter())
as_base(Outer.Field(True))
as_base(Outer.Field(False))
