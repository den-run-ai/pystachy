# A discarded attribute still runs its lookup. It need not be a callable.
from typing import Protocol


class P(Protocol):
    def __bool__(self) -> bool: ...


class Field:
    def __init__(self) -> None:
        self.__bool__: int = 1


class Hook:
    def __getattr__(self, name: str) -> int:
        print("lookup", name)
        return 1


class Raises:
    def __getattr__(self, name: str) -> int:
        print("raises")
        raise ValueError("failed")


class Missing:
    pass


def read(p: P) -> None:
    try:
        saved = p.__bool__
        print("done")
        p.__bool__
        print("again")
    except ValueError as e:
        print(e)
    except AttributeError as e:
        print(e)


read(Field())
read(Hook())
read(Raises())
read(Missing())
read([1])
