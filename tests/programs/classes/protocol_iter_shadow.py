# A callable field shadows the inherited attribute only for an explicit call.
from typing import Callable, Iterator, Protocol


class Items(Protocol):
    def __iter__(self) -> Iterator[int]: ...


class Empty:
    def __iter__(self) -> "Empty":
        return self

    def __next__(self) -> int:
        raise StopIteration


def empty() -> Empty:
    return Empty()


class L(list[int]):
    def __init__(self) -> None:
        self.append(5)
        self.__iter__: Callable[[], Empty] = empty


def check(p: Items) -> None:
    print(list(p), list(p.__iter__()))


check(L())
