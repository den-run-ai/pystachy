# pystachy: dynamic-any
# Where tuple's + or * does not take a NamedTuple held in Any, it stays itself: CPython's errors
# name its class, and a list's += iterates it.
from typing import Any, NamedTuple


class N(NamedTuple):
    x: int


a: Any = N(2)
for op in ["int+", "list+", "str+", "tuple*", "str*", "None*"]:
    try:
        if op == "int+":
            print(5 + a)
        elif op == "list+":
            print([1] + a)
        elif op == "str+":
            print("s" + a)
        elif op == "tuple*":
            print((1,) * a)
        elif op == "str*":
            print("s" * a)
        else:
            print(None * a)
    except TypeError as error:
        print(op, error)
xs: Any = [0]
xs += a
print(xs, (0,) + a, a + (3,), 3 * a, a * 2)
