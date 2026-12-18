# error: collections.abc.Callable[...] takes a list of types or ... first
# CPython raises TypeError building collections.abc's Callable[int, str], before it calls
# value(): unlike typing.Callable, it checks its first argument
from collections.abc import Callable
from typing import cast


def value() -> int:
    print("called")
    return 1


print(cast(Callable[int, str], value()))
