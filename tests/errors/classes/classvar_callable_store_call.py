# error: class attribute 'go' of 'C' may hold a function the compiler cannot identify (the value C.go = ... stores at line 22): reading it through an object is not supported (CPython binds the object to a function's first parameter, as for a method, but not to a builtin or a bound method); read it through the class (C.go), or define go with def
import sys
from typing import Callable, ClassVar


def zero() -> int:
    return 0


def one() -> int:
    return 1


def pick(flag: bool) -> Callable[[], int]:
    return one if flag else zero


class C:
    go: ClassVar[Callable[[], int]] = zero


C.go = pick(len(sys.argv) > 0)
print(C().go())  # CPython binds the object to one, which takes no argument
