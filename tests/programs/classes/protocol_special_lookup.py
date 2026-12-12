# The same protocol value can be used both explicitly and implicitly. Only
# explicit lookup can see a callable field or run __getattr__.
from typing import Callable, Protocol


class P(Protocol):
    def __getitem__(self, index: int) -> int: ...


def get(index: int) -> int:
    return 47 + index


class Field:
    def __init__(self) -> None:
        self.__getitem__: Callable[[int], int] = get


class Hook:
    def __getattr__(self, name: str) -> Callable[[int], int]:
        print("lookup", name)
        return get


class Method:
    def __getitem__(self, i: int) -> int:
        return i + 10


def index() -> int:
    print("index")
    return 1


def check(p: P) -> None:
    print(p.__getitem__(0))
    try:
        print(p[index()])
    except TypeError as e:
        print(e)


check(Field())
check(Hook())
check(Method())
check([3, 4])
