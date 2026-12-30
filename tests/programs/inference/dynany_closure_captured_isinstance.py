# pystachy: dynamic-any
# A nested function or a lambda that tests a captured Any value with isinstance() and reads it as
# the type it tested (#2273): the function loads the variable's cell for the test and again for
# the read, and the typed-IR check's dynamic guard proof kept facts only for private slots, so
# the default check warned of the read ("dyn.payload of str needs tag"), though the program printed
# what CPython prints. Now it keeps the cell's facts until a write that may store it: a call
# between the test and the read whose effects write no object leaves them.
from typing import Any


def pick(n) -> Any:
    return "s" + str(n) if n % 2 else n


def label() -> str:
    return "ab"


def outer(n):
    s = pick(n)

    def inner(k):
        if isinstance(s, str):
            return len(s) + k
        return k
    return inner(0)


def as_lambda(n: int) -> int:
    s = pick(n)
    f = lambda k: len(s) + k if isinstance(s, str) else k
    return f(1)


def after_a_call(n: int, other: str) -> int:
    s = pick(n)

    def inner(k: int) -> int:
        if isinstance(s, str):
            t = len(label()) + len(other)
            return len(s) + k + t
        return k
    return inner(0)


print(outer(1), outer(2))
print(as_lambda(3), as_lambda(4))
print(after_a_call(1, "xyz"), after_a_call(2, "xyz"))
