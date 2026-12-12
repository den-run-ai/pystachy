# error: reading method 'f' as a value requires a known callable, got None
from typing import Protocol


class P(Protocol):
    def f(self) -> int: ...


class Base:
    pass


class C(Base):
    def __getattr__(self, name: str) -> None:
        print(name)


def read(p: P) -> None:
    saved = p.f
    alias = saved
    print(alias is None)


def as_base(value: Base) -> None:
    read(value)


as_base(C())
