# error: class attribute 'go' of 'C' may hold a function the compiler cannot identify (C.go's default): reading it through an object is not supported (CPython binds the object to a function's first parameter, as for a method, but not to a builtin or a bound method); read it through the class (C.go), or define go with def
from typing import Callable, ClassVar


def adder(k: int) -> Callable[[int], int]:
    def add(x: int) -> int:
        return x + k

    return add


class C:
    go: ClassVar[Callable[[int], int]] = adder(3)


print(C().go(1))  # CPython passes the object as x and 1 as an extra argument
