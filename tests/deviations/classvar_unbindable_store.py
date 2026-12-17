# A function that cannot take the object (*args: int), stored into a subclass's ClassVar
# after the class is defined, raises NotImplementedError when called through a base-class
# read of the subclass's object, where CPython binds it and passes the object; see
# docs/language/compatibility.md ("Functions bound through a class attribute").
from typing import Callable, ClassVar


def neg(*args: int) -> int:
    return len(args)


def neg2(*args: int) -> int:
    return 10 + len(args)


class G:
    f: ClassVar[Callable[[int], int]] = abs


class H(G):
    f: ClassVar[Callable[[int], int]] = neg


def call(g: G) -> int:
    return g.f(-3)


H.f = neg2
print(call(G()), H.f(-3))
try:
    print(call(H()))
except NotImplementedError as e:
    print("NotImplementedError", e)
