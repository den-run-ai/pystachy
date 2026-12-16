# error: C does not implement P.take() here: the callable for 'take' cannot take every object for 'other'
from typing import Callable, Protocol


class P(Protocol):
    def take(self, other: object, /) -> str: ...


def helper(other: int) -> str:
    return str(other)


class C:
    def __getattr__(self, name: str) -> Callable[[int], str]:
        return helper


p: P = C()
print(p.take("x"))  # CPython prints x. The hook returns a narrower callable.
