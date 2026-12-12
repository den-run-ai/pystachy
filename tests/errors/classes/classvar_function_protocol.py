# error: class attribute 'go' of 'C' holds a function (go = ...): reading it through an object is not supported (CPython binds the object to the function's first parameter, as for a method); read it through the class (C.go), or define go with def
from typing import Callable, ClassVar, Protocol


class P(Protocol):
    def go(self) -> int: ...


def minus() -> int:
    return -7


class C:
    go: "ClassVar[Callable[[], int]]" = minus


def run(p: P) -> int:
    return p.go()


print(run(C()))
