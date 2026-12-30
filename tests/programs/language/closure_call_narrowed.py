# A closure tests a variable of the function around it, calls code of unknown effects (a
# Callable parameter, a Callable field, a bound method value), then reads the variable: no
# function but its owner stores it, and the owner does not run during the call, so the test
# still holds, as the IR check's proofs show (#2277: the default check warned of the read).
# Optional, union and class narrowings; a lambda's conditional expression, a def's if statement.
from collections.abc import Callable


def one() -> int:
    return 1


class Box:
    def __init__(self, cb: Callable[[], int]) -> None:
        self.cb = cb

    def two(self) -> int:
        return 2


class Animal:
    pass


class Dog(Animal):
    def bark(self) -> str:
        return "woof"


def issue(n: str | None, cb: Callable[[], int]) -> int:
    g = lambda: cb() + len(n) if n is not None else -1
    return g()


def def_if(n: str | None, cb: Callable[[], int]) -> int:
    def g() -> int:
        if n is not None:
            k = cb()
            return k + len(n)
        return -1

    return g()


def lambda_field(n: str | None, b: Box) -> int:
    g = lambda: b.cb() + len(n) if n is not None else -1
    return g()


def bound_method(n: str | None, b: Box) -> int:
    m = b.two

    def g() -> int:
        return m() + len(n) if n is not None else -1

    return g()


def union_isinstance(n: int | str, cb: Callable[[], int]) -> int:
    def g() -> int:
        if isinstance(n, str):
            k = cb()
            return k + len(n)
        return n + cb()

    return g()


def class_isinstance(a: Animal, cb: Callable[[], int]) -> str:
    def g() -> str:
        if isinstance(a, Dog):
            cb()
            return a.bark()
        return "?"

    return g()


print(issue("ab", one), issue(None, one))
print(def_if("abc", one), def_if(None, one))
print(lambda_field("ab", Box(one)), lambda_field(None, Box(one)))
print(bound_method("ab", Box(one)), bound_method(None, Box(one)))
print(union_isinstance("abcd", one), union_isinstance(5, one))
print(class_isinstance(Dog(), one), class_isinstance(Animal(), one))
