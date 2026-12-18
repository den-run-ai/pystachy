# pystachy: dynamic-any
# a def statement binds its name: in a loop and in a try block, what isinstance() said of the
# variable before does not hold after it
from typing import Any


def boom() -> None:
    raise ValueError("v")


def loop(x: Any) -> None:
    if isinstance(x, str):
        for i in range(2):
            if i == 1:
                print(len(x))
            else:
                print("first", len(x))

            def x() -> int:
                return 7


def handler(x: Any) -> None:
    if isinstance(x, str):
        try:

            def x() -> int:
                return 7

            boom()
        except ValueError:
            print(len(x))


for fn in [loop, handler]:
    try:
        fn("hello")
    except TypeError as e:
        print("TypeError:", e)
