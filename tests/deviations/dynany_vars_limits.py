# pystachy: dynamic-any
# vars() of an Any value Pystachy has no __dict__ for raises NotImplementedError: a class object
# (CPython's mappingproxy of its namespace), a function's, and an object whose __init__ assigns
# its attributes in an order known only at run time, or that holds a typed container no Any value
# can stand for (its copy would not be the object CPython's dict holds)
from dataclasses import dataclass
from typing import Any


class Point:
    def __init__(self) -> None:
        self.x = 1


class Branchy:
    def __init__(self, flip: bool) -> None:
        if flip:
            self.a = 1
            self.b = 2
        else:
            self.b = 2
            self.a = 1


@dataclass
class Tagged:
    name: str
    tags: list[str]


def f() -> int:
    return 1


def main() -> None:
    values: list[Any] = [Point, f, Branchy(True), Tagged("t", ["a"]), Point()]
    for v in values:
        try:
            print(sorted(dict(vars(v)).keys()))
        except NotImplementedError as e:
            print("NotImplementedError", e)


main()
