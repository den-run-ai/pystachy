# pystachy: dynamic-any
# A Callable's type may be type, function, method or builtin_function_or_method, which its
# erased identity no longer tells apart: comparing it with one of those, with another Callable's
# type, or by == with a value that is no class raises NotImplementedError (CPython compares).
from typing import Any, Callable


def increment(value: int) -> int:
    return value + 1


function: Callable[[int], int] = increment
held: Any = function
plain: Any = increment
three: Any = 3
for other in [int, plain, function]:
    try:
        print(type(held) is type(other))
    except NotImplementedError as exc:
        print(exc)
try:
    print(type(held) is type)
except NotImplementedError as exc:
    print(exc)
try:
    print(type(held) == three)
except NotImplementedError as exc:
    print(exc)
