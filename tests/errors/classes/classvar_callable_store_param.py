# error: class attribute 'go' of 'C' may hold a function the compiler cannot identify (the value C.go = ... stores at line 14): reading it through an object is not supported (CPython binds the object to a function's first parameter, as for a method, but not to a builtin or a bound method); read it through the class (C.go), or define go with def
from typing import Callable, ClassVar


def minus() -> int:
    return -7


class C:
    go: ClassVar[Callable[[], int]] = minus


def install(f: Callable[[], int]) -> None:
    C.go = f


install(minus)
print(C().go())  # CPython binds the object to minus, which takes no argument
