# error: typing.cast() is only supported with a type as its first argument
from typing import cast


def f(x: int) -> int:
    t = int
    return cast(t, x)


print(f(1))
