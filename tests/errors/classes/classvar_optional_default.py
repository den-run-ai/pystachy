# error: class attribute 'g' of 'G' holds a function (g = ...): reading it through an object is not supported (CPython binds the object to the function's first parameter, as for a method); read it through the class (G.g), or define g with def
# An optional Callable's default function binds as a Callable's does (#2120).
from typing import Callable


def keep(x: object, y: int = 8) -> int:
    return y


class G:
    g: Callable[[int], int] | None = keep


x = G().g
print(x(5) if x is not None else 0)
