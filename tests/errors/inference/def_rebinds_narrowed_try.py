# error: closed union arithmetic requires narrowing with isinstance() first
from typing import Callable


def mk() -> Callable[[], int] | int:
    return 3


def boom() -> None:
    raise ValueError("v")


def f() -> None:
    x: Callable[[], int] | int = mk()
    if isinstance(x, int):
        try:

            def x() -> int:
                return 7

            boom()
        except ValueError:
            print(x + 1)  # (the def in the try block bound x)


f()
