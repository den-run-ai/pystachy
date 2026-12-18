# error: closed union arithmetic requires narrowing with isinstance() first
from typing import Callable


def mk() -> Callable[[], int] | int:
    return 3


def f() -> None:
    x: Callable[[], int] | int = mk()
    if isinstance(x, int):
        for i in range(2):
            if i == 1:
                print(x + 1)  # (the def below bound x on the pass before)

            def x() -> int:
                return 7


f()
