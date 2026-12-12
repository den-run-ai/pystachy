# The table knows Base. A method lookup still depends on the actual class.
from typing import Callable, Protocol


class P(Protocol):
    def f(self) -> int: ...


def one() -> int:
    print("called")
    return 1


class Base:
    pass


class Missing(Base):
    pass


class Getter(Base):
    @property
    def f(self) -> Callable[[], int]:
        print("getter")
        return one


class Child(Getter):
    pass


class Raises(Base):
    @property
    def f(self) -> Callable[[], int]:
        print("raises")
        raise ValueError("failed")


class Hook(Base):
    def __getattr__(self, name: str) -> Callable[[], int]:
        print("lookup", name)
        return one


class Fails(Base):
    @property
    def f(self) -> Callable[[], int]:
        print("failed lookup")
        raise AttributeError("missing")


class Recovery(Fails):
    def __getattr__(self, name: str) -> Callable[[], int]:
        print("fallback", name)
        return one


class Method(Base):
    def f(self) -> int:
        return one()


class Field(Base):
    def __init__(self, present: bool) -> None:
        if present:
            self.f: Callable[[], int] = one


class Fallback(Field):
    def __getattr__(self, name: str) -> Callable[[], int]:
        print("field fallback", name)
        return one


def read(p: P) -> None:
    try:
        saved = p.f
        print("read")
    except AttributeError as e:
        print(e)
    except ValueError as e:
        print(e)


def as_base(value: Base) -> None:
    read(value)


as_base(Base())
as_base(Missing())
as_base(Getter())
as_base(Child())
as_base(Raises())
as_base(Hook())
as_base(Method())
as_base(Fails())
as_base(Recovery())
as_base(Field(True))
as_base(Field(False))
as_base(Fallback(False))
