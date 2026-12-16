# error: class attribute 'go' of 'C' holds a function (go = ...): reading it through an object is not supported (CPython binds the object to the function's first parameter, as for a method); read it through the class (C.go), or define go with def
from typing import Callable, ClassVar


def minus() -> int:
    return -7


class Base:
    run: ClassVar[Callable[[], int]] = minus


class C:
    go: ClassVar[Callable[[], int]] = Base.run


print(C().go())
