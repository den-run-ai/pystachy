# A subclass's own function or lambda binds the object even where a base's
# object reads it, as CPython looks the attribute up on the object's class.
from typing import Callable, ClassVar


def neg(x: int) -> int:
    return -x


def pick(x: object, y: int = 5) -> int:
    return y


class C:
    f: ClassVar[Callable[[int], int]] = abs


class D(C):
    f: ClassVar[Callable[[int], int]] = neg


class E(C):
    f: ClassVar[Callable[[int], int]] = lambda x: x * 2


class F(E):
    pass


class G(C):
    f: ClassVar[Callable[[int], int]] = pick


def run(c: C) -> None:
    try:
        print(type(c).__name__, c.f(-3))
    except TypeError as e:
        print(type(c).__name__, "TypeError", e)


for c in [C(), D(), E(), F(), G()]:
    run(c)
g: C = G()
kept = g.f
print(kept(-9), C().f(-9), D.f(4), E.f(4), F.f(5), G.f(6))
# Read through the subclass's own objects, which hold the function bound.
print(G().f(7))
d: D = D()
try:
    print(d.f(1))
except TypeError as e:
    print("D TypeError", e)
