# Builtins and unary operators look on the class. Reading the same special
# methods explicitly still sees fields and __getattr__.
from typing import Callable, Protocol


class P(Protocol):
    def __len__(self) -> int: ...
    def __neg__(self) -> int: ...
    def __abs__(self) -> int: ...


def value() -> int:
    return 7


class Field:
    def __init__(self) -> None:
        self.__len__: Callable[[], int] = value
        self.__neg__: Callable[[], int] = value
        self.__abs__: Callable[[], int] = value


class Hook:
    def __getattr__(self, name: str) -> Callable[[], int]:
        print("lookup", name)
        return value


class Method:
    def __len__(self) -> int:
        return 5

    def __neg__(self) -> int:
        return -5

    def __abs__(self) -> int:
        return 5


def check(p: P) -> None:
    try:
        print(len(p))
    except TypeError as e:
        print(e)
    try:
        print(-p)
    except TypeError as e:
        print(e)
    try:
        print(abs(p))
    except TypeError as e:
        print(e)
    print(p.__len__(), p.__neg__(), p.__abs__())


check(Field())
check(Hook())
check(Method())
