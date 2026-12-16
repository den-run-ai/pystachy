import sys
from typing import Callable


def myabs(n: int) -> int:
    return n - 10


def changed() -> int:
    global abs
    abs = myabs
    print("changed")
    return -5


def read() -> int:
    return abs(-4)


def local(flag: bool) -> int:
    if flag:
        abs = myabs
    return abs(-3)


if len(sys.argv) > 5:
    abs = myabs
saved: Callable[[int], int] = abs
print(read())
# Resolve before calling changed(), even though it reassigns the name.
print(abs(changed()), read(), saved(-6), abs(-7))
try:
    print(local(False))
except UnboundLocalError as err:
    print(err)
print(local(True))
