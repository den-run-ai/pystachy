# Where a subclass replaces a ClassVar function with one that cannot take the object
# (*args: int), objects of the base and objects that assign their own function still
# call theirs, and reads through the class still call the function unbound.
from typing import Callable, ClassVar


def neg(*args: int) -> int:
    return len(args)


class G:
    f: ClassVar[Callable[[int], int]] = abs


class H(G):
    f: ClassVar[Callable[[int], int]] = neg


class F:
    f: Callable[[int], int] = neg


def call(g: G) -> int:
    return g.f(-3)


print(call(G()), H.f(-3), G.f(-5))
b = F()
b.f = abs
print(b.f(-3), F.f(-3))
