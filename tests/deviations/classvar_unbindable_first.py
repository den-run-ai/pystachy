# A subclass's ClassVar function whose first parameter cannot take the object (x: int)
# raises NotImplementedError when called through a base-class read of the subclass's
# object; CPython passes the object as x and raises TypeError from x + len(rest); see
# docs/language/compatibility.md ("Functions bound through a class attribute").
from typing import Callable, ClassVar


def first(x: int, *rest: int) -> int:
    return x + len(rest)


class G:
    f: ClassVar[Callable[[int], int]] = abs


class H(G):
    f: ClassVar[Callable[[int], int]] = first


def call(g: G) -> int:
    return g.f(-3)


print(call(G()), H.f(-3))
try:
    print(call(H()))
except NotImplementedError as e:
    print("NotImplementedError", e)
except TypeError:
    print("TypeError")
