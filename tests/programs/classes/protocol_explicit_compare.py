# must keep compiling: explicit comparison methods whose parameter is the implementation's type
from typing import Protocol


class S(Protocol):
    def __eq__(self, other: str, /) -> bool: ...
    def __ne__(self, other: str, /) -> bool: ...
    def __lt__(self, other: str, /) -> bool: ...
    def __ge__(self, other: str, /) -> bool: ...
    def __add__(self, other: str, /) -> str: ...
    def __len__(self) -> int: ...


class L(Protocol):
    def __eq__(self, other: list[int], /) -> bool: ...
    def __lt__(self, other: list[int], /) -> bool: ...


class T(Protocol):
    def __eq__(self, other: tuple[int, ...], /) -> bool: ...


class Own:
    def __init__(self, n: int) -> None:
        self.n = n

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Own) and other.n == self.n


class O(Protocol):
    def __eq__(self, other: Own | None, /) -> bool: ...


def s(p: S) -> None:
    print(p.__eq__("x"), p.__eq__("y"), p.__ne__("y"), p.__lt__("y"), p.__ge__("y"), p.__add__("z"), p.__len__(), p == "x", p != "x")


def l(p: L) -> None:
    print(p.__eq__([1, 2]), p.__eq__([1]), p.__lt__([1, 3]), p == [1, 2])


def t(p: T) -> None:
    print(p.__eq__((1, 2)), p.__eq__((1,)))


def o(p: O) -> None:
    print(p.__eq__(Own(1)), p.__eq__(Own(2)), p.__eq__(None), p == Own(1), p == None)


s("x")
l([1, 2])
tt: tuple[int, ...] = (1, 2)
t(tt)
t((1, 2))
o(Own(1))
