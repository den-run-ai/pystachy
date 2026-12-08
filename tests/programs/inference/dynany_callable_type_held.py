# pystachy: dynamic-any
# A Callable's type is a function's, a method's, a builtin's or a class's, by what it was made
# from: compared with one of those, with another Callable's type, or by == with a value that is no
# class, as CPython compares.
from typing import Any, Callable


def increment(value: int) -> int:
    return value + 1


function: Callable[[int], int] = increment
held: Any = function
plain: Any = increment
three: Any = 3
for other in [int, plain, function]:
    print(type(held) is type(other))
print(type(held) is type)
print(type(held) == three)
