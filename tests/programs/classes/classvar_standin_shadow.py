# a subclass overriding a ClassVar function with one of the program's own heapq module (.path),
# not lib/'s stand-in for CPython's builtin heappush, binds it to the object, as CPython does (#2117)
import heapq
from typing import Callable, ClassVar


def ident(x: int) -> int:
    return x


class Base:
    op: ClassVar[Callable[[int], int]] = ident


class Derived(Base):
    op: ClassVar[Callable[[int], int]] = heapq.heappush


print(Base.op(5), Derived().op(5))
