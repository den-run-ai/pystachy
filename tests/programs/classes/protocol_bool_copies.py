# Unused local copies need the lookup once, even if it raises.
from typing import Protocol


class P(Protocol):
    def __bool__(self) -> bool: ...


class Field:
    def __init__(self) -> None:
        self.__bool__: int = 0


class Hook:
    def __getattr__(self, name: str) -> int:
        print("read", name)
        return 1


class Raises:
    def __getattr__(self, name: str) -> int:
        raise ValueError(name)


def simple(p: P) -> None:
    saved = p.__bool__
    other = saved
    print("simple")


def discard(p: P) -> None:
    try:
        saved = p.__bool__
        other = saved
        copy = other
        print("copied")
        left = right = p.__bool__
        again = left
        also = right
        print("chained")
    except ValueError as e:
        print("failed", e)


simple(Field())
simple(Hook())
discard(Field())
discard(Hook())
discard(Raises())
