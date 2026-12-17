# A subclass's ClassVar function that cannot take the object (*args: int) raises
# NotImplementedError when called through a base-class read of the subclass's object,
# where CPython binds it and passes the object; see docs/language/compatibility.md
# ("Functions bound through a class attribute"). Base objects still call the base's function.
from typing import Callable, ClassVar


def neg(*args: int) -> int:
    return len(args)


class G:
    f: ClassVar[Callable[[int], int]] = abs


class H(G):
    f: ClassVar[Callable[[int], int]] = neg


def call(g: G) -> int:
    return g.f(-3)


print(call(G()), H.f(-3))
try:
    print(call(H()))
except NotImplementedError as e:
    print("NotImplementedError", e)
