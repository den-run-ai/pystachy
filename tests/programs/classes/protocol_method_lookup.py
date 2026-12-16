# must keep compiling: methods (also inherited, static, of a list subclass, of builtin types) as
# implementations; a method that calls a callable field reads it at the call, as CPython does
from typing import Callable, Protocol


class P(Protocol):
    def f(self, x: int, /) -> int: ...


class A(Protocol):
    def append(self, x: int, /) -> None: ...


def first(x: int) -> int:
    return 1


def second(x: int) -> int:
    return 2


class C:
    def __init__(self) -> None:
        self.g: Callable[[int], int] = first

    def f(self, x: int, /) -> int:
        return self.g(x)


class D(C):
    pass


class S:
    @staticmethod
    def f(x: int, /) -> int:
        return x + 40


class H:
    def __getattr__(self, name: str) -> int:
        return 7

    def f(self, x: int, /) -> int:
        return self.other + x


class Stack(list[int]):
    pass


def change(c: C) -> int:
    c.g = second
    return 0


def check(p: P, c: C) -> None:
    saved = p.f
    print(p.f(change(c)), saved(0))


def push(a: A) -> int:
    a.append(3)
    return 0


c = C()
check(c, c)
d = D()
check(d, d)
check(S(), c)
check(H(), c)
xs: list[int] = [1]
print(push(xs), push(Stack()), xs)
