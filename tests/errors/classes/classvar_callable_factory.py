# error: class attribute 'go' of 'C' may hold a function the compiler cannot identify (C.go's default): reading it through an object is not supported (CPython binds the object to a function's first parameter, as for a method, but not to a builtin or a bound method); read it through the class (C.go), or define go with def
from typing import Callable, ClassVar


def make() -> Callable[[], int]:
    def inner() -> int:
        return 5

    return inner


class C:
    go: ClassVar[Callable[[], int]] = make()


print(C().go())  # CPython binds the object to inner, which takes no argument
