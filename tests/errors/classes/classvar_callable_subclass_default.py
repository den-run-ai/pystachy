# error: class attribute 'go' of 'B' may hold a function the compiler cannot identify (S.go's default): reading it through an object is not supported (CPython binds the object to a function's first parameter, as for a method, but not to a builtin or a bound method); read it through the class (B.go), or define go with def
from typing import Callable, ClassVar


def make() -> Callable[[str], int]:
    def inner(s: str) -> int:
        return 5

    return inner


class B:
    go: ClassVar[Callable[[str], int]] = len


class S(B):
    go: ClassVar[Callable[[str], int]] = make()


def use(b: B) -> int:
    return b.go("ab")  # an S binds the object to inner


print(use(B()), use(S()))
