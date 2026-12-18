# error: typing.Final[...] takes one argument
# CPython raises TypeError building Final[int, str], before it calls value()
from typing import Final, cast


def value() -> int:
    print("called")
    return 1


print(cast(Final[int, str], value()))
