# a parameter named __pys_is_any (the name lib's mappingproxy uses for its test of an Any value)
# is the callable passed in: a call of it runs that callable, as in CPython
from typing import Callable


def probe(__pys_is_any: Callable[[int], bool], x: int) -> str:
    if __pys_is_any(x):
        return "called: true"
    return "called: false"


def yes(v: int) -> bool:
    print("yes() ran with", v)
    return True


def no(v: int) -> bool:
    print("no() ran with", v)
    return False


print(probe(yes, 3))
print(probe(no, 4))
