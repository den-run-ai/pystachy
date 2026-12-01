# error: unpacking a Any into the arguments of __main__.total() is not supported (a tuple's items are)
# pystachy: dynamic-any
# Run-time binding takes fixed signatures: a function with *args (or **kwargs) keeps the
# compile-time rejection of an Any pack
from typing import Any


def total(*xs: int) -> int:
    return sum(xs)


nums: Any = [1, 2, 3]
print(total(*nums))
