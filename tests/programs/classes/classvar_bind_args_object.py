# Functions taking *args: object bind the object wherever a class attribute holds them:
# a subclass's ClassVar read through a base, a default kept beside an object's own
# assignment, a store after the class is defined and a default made by a call.
from typing import Callable, ClassVar


def count(*args: object) -> int:
    return len(args)


def count10(*args: object) -> int:
    return 10 + len(args)


def pick(which: int) -> Callable[[int], int]:
    return count if which else abs


class G:
    f: ClassVar[Callable[[int], int]] = abs


class H(G):
    f: ClassVar[Callable[[int], int]] = count


class K(G):
    f: ClassVar[Callable[[int], int]] = pick(1)


class L(G):
    f: ClassVar[Callable[[int], int]] = count


class F:
    f: Callable[[int], int] = count


def call(g: G) -> int:
    return g.f(-3)


L.f = count10
print(call(G()), call(H()), call(K()), call(L()), H.f(-3), L.f(-3))
a = F()
b = F()
b.f = abs
print(a.f(-3), b.f(-3), F.f(-3))
