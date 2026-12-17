# A class attribute's default function that cannot take the object (*args: int), in a
# class where another object assigns its own function, raises NotImplementedError when
# called through an object that kept the default, where CPython binds it and passes the
# object; see docs/language/compatibility.md ("Functions bound through a class attribute").
from typing import Callable


def neg(*args: int) -> int:
    return len(args)


class H:
    f: Callable[[int], int] = neg


a = H()
b = H()
b.f = abs
print(b.f(-3), H.f(-3))
try:
    print(a.f(-3))
except NotImplementedError as e:
    print("NotImplementedError", e)
