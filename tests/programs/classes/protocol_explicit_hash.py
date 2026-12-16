from typing import Protocol


class P(Protocol):
    def __hash__(self) -> int: ...


class Custom:
    def __hash__(self) -> int:
        return -1


def check(p: P) -> None:
    try:
        print("explicit", p.__hash__())
    except TypeError as err:
        print("explicit", err)
    try:
        print("implicit", hash(p))
    except TypeError as err:
        print("implicit", err)


check([1])
check({1: 2})
check({3})
check(frozenset([1]))
check((1,))
check(Custom())
