# error: class attribute 'f' of 'D' holds a function (f = ...): reading it through an object of its base 'C' is not supported (CPython binds the object to the function's first parameter where the object is a 'D', as for a method); read it through the class (D.f), or define f with def
# A function taking *args cannot be bound with the Callable's signature here.
from typing import Callable, ClassVar


def total(*xs: int) -> int:
    return len(xs)


class C:
    f: ClassVar[Callable[[int], int]] = abs


class D(C):
    f: ClassVar[Callable[[int], int]] = total


def run(c: C) -> int:
    return c.f(-3)


print(run(C()))
print(run(D()))
