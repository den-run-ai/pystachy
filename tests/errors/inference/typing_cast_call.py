# error: typing.cast() is only supported with a type as its first argument
from typing import cast


def pick() -> type:
    return int


print(cast(pick(), 1))
