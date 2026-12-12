# Calling, setting and deleting items evaluate their operands before the
# missing class slot raises. The explicit methods still use their fields.
from typing import Callable, Protocol


class P(Protocol):
    def __call__(self, i: int) -> int: ...
    def __delitem__(self, i: int) -> None: ...
    def __setitem__(self, i: int, v: int) -> None: ...


def get(i: int) -> int:
    return i + 10


def delete(i: int) -> None:
    print("delete", i)


def store(i: int, v: int) -> None:
    print("store", i, v)


class C:
    def __init__(self) -> None:
        self.__call__: Callable[[int], int] = get
        self.__delitem__: Callable[[int], None] = delete
        self.__setitem__: Callable[[int, int], None] = store


def index() -> int:
    print("index")
    return 0


def check(p: P) -> None:
    print(p.__call__(0))
    p.__delitem__(3)
    p.__setitem__(4, 5)
    try:
        print(p(index()))
    except TypeError as e:
        print(e)
    try:
        del p[index()]
    except TypeError as e:
        print(e)
    try:
        p[index()] = 6
    except TypeError as e:
        print(e)


check(C())
