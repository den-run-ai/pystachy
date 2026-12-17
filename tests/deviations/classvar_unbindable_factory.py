# A subclass's ClassVar default made by a call, which returns a function that cannot take
# the object (*args: int), raises NotImplementedError when called through a base-class read
# of the subclass's object, where CPython binds it and passes the object; see
# docs/language/compatibility.md ("Functions bound through a class attribute").
from typing import Callable, ClassVar


def neg(*args: int) -> int:
    return len(args)


def pick(which: int) -> Callable[[int], int]:
    return neg if which else abs


class G:
    f: ClassVar[Callable[[int], int]] = abs


class H(G):
    f: ClassVar[Callable[[int], int]] = pick(1)


class K(G):
    f: ClassVar[Callable[[int], int]] = pick(0)


def call(g: G) -> int:
    return g.f(-3)


print(call(G()), call(K()), H.f(-3))
try:
    print(call(H()))
except NotImplementedError as e:
    print("NotImplementedError", e)
