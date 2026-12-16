# error: class attribute 'go' of 'C' may hold a function the compiler cannot identify (the value C.go = ... stores at line 15): reading it through an object is not supported (CPython binds the object to a function's first parameter, as for a method, but not to a builtin or a bound method); read it through the class (C.go), or define go with def
from typing import Callable, ClassVar

handler: Callable[[], int] = lambda: 3


def zero() -> int:
    return 0


class C:
    go: ClassVar[Callable[[], int]] = zero


C.go = handler
print(C().go())  # CPython binds the object to the lambda, which takes no argument
