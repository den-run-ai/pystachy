# pystachy: dynamic-any
# type() of an Any value that holds a Callable, compared with a class object or another value:
# a Callable's type is a function's, a method's, a builtin's or a class's, never another class.
from typing import Any, Callable


class Box:
    def __init__(self, value: int) -> None:
        self.value = value


class Point:
    pass


class Counter:
    def bump(self, value: int) -> int:
        return value + 1


def increment(value: int) -> int:
    return value + 1


def marked(value: Any, label: str) -> Any:
    print(label)
    return value


def check(value: Any, cls: Any) -> None:
    print(type(value) is cls, type(value) is not cls, type(value) == cls, type(value) != cls)
    print(cls is type(value), cls == type(value), cls is not type(value), cls != type(value))
    print(type(value) is Box, type(value) is not Point, type(value) == int, type(value) != str)


function: Callable[[int], int] = increment
method: Callable[[int], int] = Counter().bump
lam: Callable[[int], int] = lambda v: v * 2
builtin: Callable[[Any], int] = len
values: list[Any] = [function, method, lam, builtin]
for value in values:
    check(value, Box)
    check(value, int)
    check(value, list)
    print(value(2) if value is not builtin else value("ab"))
three: Any = 3
nothing: Any = None
for value in values:
    print(type(value) is three, type(value) is nothing, nothing is type(value))
    print(type(value) is type(Box(1)), type(Point()) is type(value), type(value) is not type(three))
# both sides run, left first, before either is compared
print(type(marked(function, "left")) is marked(Box, "right"))
print(marked(Point, "first") is type(marked(method, "second")))
# objects that are not Callables compare as before
check(Box(1), Box)
check(3, int)
check([1], list)
