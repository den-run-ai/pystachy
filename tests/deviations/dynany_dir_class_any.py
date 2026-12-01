# pystachy: dynamic-any
# dir() of a class or function held in Any raises NotImplementedError, where CPython lists the
# class's namespace or the function's attributes: an Any value's dir() lists the names of an
# object's class or of a builtin type (dynany_dir_any.py), and a class the program names keeps
# typed code's compile-time rejection
from typing import Any


class Box:
    def __init__(self) -> None:
        self.value = 1


def f() -> int:
    return 1


def main() -> None:
    values: list[Any] = [Box(), Box, f]
    for v in values:
        try:
            print("value" in dir(v))
        except NotImplementedError as e:
            print("NotImplementedError", e)


main()
