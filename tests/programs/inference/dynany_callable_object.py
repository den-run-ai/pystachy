# pystachy: dynamic-any
# callable() of an Any value that holds an object whose class defines __call__: the compiler
# read the dispatcher's name, "callable", as a call's shape and ended with a traceback.
from typing import Any


class Adder:
    def __init__(self, n: int) -> None:
        self.n = n

    def __call__(self, x: int) -> int:
        return x + self.n


class Plain:
    def __init__(self) -> None:
        self.n = 1


def double(x: int) -> int:
    return 2 * x


a: Any = Adder(5)
print(callable(a), a(2))

values: list[Any] = [Adder(1), Plain(), double, len, 3, "s", None, Adder, Plain, [1], {"k": 1}]
for v in values:
    print(type(v).__name__, callable(v))


def calls(v: Any) -> str:
    if callable(v):
        return "callable"
    return "not callable"


print(calls(Adder(2)), calls(Plain()), calls(double), calls(7))
