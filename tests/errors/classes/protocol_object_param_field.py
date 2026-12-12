# error: C does not implement P.take() here: the callable for 'take' cannot take every object for 'other'
from typing import Callable, Protocol


class P(Protocol):
    def take(self, other: object, /) -> str: ...


def helper(other: int) -> str:
    return str(other)


class C:
    def __init__(self) -> None:
        self.take: Callable[[int], str] = helper


p: P = C()
print(p.take("x"))  # CPython prints x. Converting the argument to int raises.
