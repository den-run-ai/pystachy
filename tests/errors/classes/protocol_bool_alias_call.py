# error: expected Callable[[], bool], got int (making the table of C as P (for __bool__)
from typing import Protocol


class P(Protocol):
    def __bool__(self) -> bool: ...


class C:
    def __init__(self) -> None:
        self.__bool__: int = 1


def read(p: P) -> None:
    saved = p.__bool__
    alias = saved

    def invoke() -> bool:
        return alias()

    print(invoke())


read(C())
