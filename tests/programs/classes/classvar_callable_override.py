# A subclass may bind a class attribute again. Builtins do not bind the
# object, and reads through a class or type() do not either; an instance's
# own value replaces any class function.
from typing import Callable, ClassVar


def neg(x: int) -> int:
    return -x


def plus(x: int) -> int:
    return x + 100


class C:
    f: ClassVar[Callable[[int], int]] = abs
    low: ClassVar[Callable[[str], str]] = str.lower


class D(C):
    f: ClassVar[Callable[[int], int]] = int


class E(D):
    pass


class F(C):
    f: ClassVar[Callable[[int], int]] = lambda x: x * 2


class G:
    f: ClassVar[Callable[[int], int]] = abs

    def __init__(self, own: bool) -> None:
        if own:
            self.f = plus


class H(G):
    f: ClassVar[Callable[[int], int]] = neg


def run(c: C) -> None:
    print(type(c).__name__, c.f(-5))


def call(g: G) -> None:
    try:
        print(g.f(-3))
    except TypeError as e:
        print("TypeError", e)


for c in [C(), D(), E()]:
    run(c)
print(C().f(-3), D().f(-3), E().f(-3))
print(C.f(-4), D.f(-4), E.f(-4), F.f(-4), C.low("XY"), F.low("Q"))
call(G(False))
call(G(True))
call(H(True))
call(H(False))
