# Errors about an object of a nested class name it by its class's __name__ (D, not Outer.D), as
# CPython's do; __qualname__, the class's repr and property errors keep the qualified name
from abc import ABC, abstractmethod


class A:
    def __init__(self) -> None:
        self.k = 1


class B(A):
    def __init__(self) -> None:
        super().__init__()
        self.x = 10


class Outer:
    class D(A):
        pass

    class E:
        def __init__(self) -> None:
            self.v = 3

    class H:
        def __init__(self, n: int) -> None:
            self.n = n

        def __eq__(self, other: object) -> bool:
            return isinstance(other, Outer.H) and other.n == self.n

    class S:
        __slots__ = ("a",)

        def __init__(self) -> None:
            self.a = 1

    class P:
        def __init__(self) -> None:
            self._p = 1

        @property
        def p(self) -> int:
            return self._p

    class Abs(ABC):
        @abstractmethod
        def f(self) -> int: ...


def show(o: A) -> None:
    try:
        print(getattr(o, "x"))
    except AttributeError as ex:
        print(ex)


def union_read(flag: bool) -> None:
    v: B | Outer.E = B() if flag else Outer.E()
    try:
        print(v.x)  # type: ignore
    except AttributeError as ex:
        print(ex)


def unhashable() -> None:
    try:
        print(len({Outer.H(1)}))
    except TypeError as ex:
        print(ex)


def slots(name: str) -> None:
    o = Outer.S()
    try:
        setattr(o, name, 2)
        print(o.a)
    except AttributeError as ex:
        print(ex)


def prop() -> None:
    o = Outer.P()
    try:
        o.p = 2  # type: ignore
    except AttributeError as ex:
        print(ex)


def abstract() -> None:
    try:
        Outer.Abs()  # type: ignore
    except TypeError as ex:
        print(ex)


show(B())
show(Outer.D())
union_read(True)
union_read(False)
unhashable()
slots("a")
slots("b")
prop()
abstract()
d = Outer.D()
print(type(d).__name__, type(d).__qualname__, type(d))
print(repr(d).split(" object at ")[0])
