# error: class attribute 'go' of 'C' holds a function (go = ...): reading it through an object is not supported (CPython binds the object to the function's first parameter, as for a method); read it through the class (C.go), or define go with def
from typing import Callable, ClassVar as CV


def twice(c: "C") -> int:
    return 2 * c.x


alias: Callable[["C"], int] = twice


class C:
    x = 5
    go: CV[Callable[["C"], int]] = alias


saved = C().go
print(saved(C()))
