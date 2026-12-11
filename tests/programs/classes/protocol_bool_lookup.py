# An explicit p.__bool__() of a protocol value whose object's class defines no __bool__ method:
# CPython reads the attribute from the object, a callable field's or what __getattr__ gives,
# and calls it (protocol_explicit_bool.py: a class that has neither raises AttributeError)
from typing import Callable, Protocol


class P(Protocol):
    def f(self) -> int: ...


def no() -> bool:
    print("no")
    return False


def yes() -> bool:
    print("yes")
    return True


class Field:
    def __init__(self) -> None:
        self.__bool__: Callable[[], bool] = no

    def f(self) -> int:
        return 0


class Fallback:
    def f(self) -> int:
        return 1

    def __getattr__(self, name: str) -> Callable[[], bool]:
        print("getattr", name)
        return yes


class Base:
    def f(self) -> int:
        return 2


class Derived(Base):
    def __getattr__(self, name: str) -> Callable[[], bool]:
        print("getattr", name)
        return no


def check(p: P) -> bool:
    return p.__bool__()


ps: list[P] = [Field(), Fallback(), Derived()]
for p in ps:
    print(check(p))
