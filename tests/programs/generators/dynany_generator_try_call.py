# pystachy: dynamic-any
# A generator that calls next() inside try, where the call's dynamic result reaches the blocks
# after it: values, an int past the small range keeps its identity, and the loop ends at
# StopIteration
from typing import Any


def items(xs: list[int]):
    it = iter(xs)
    try:
        while True:
            x = next(it)
            yield x
            yield x + 1
    except StopIteration:
        return


print(list(items([1, 2, 3])))
v: Any = 2 ** 62
got = list(items([v, 7]))
print(got, got[0] == v, got[0] is v)
g: Any = items([5])
print(next(g), next(g), next(g, "end"))
