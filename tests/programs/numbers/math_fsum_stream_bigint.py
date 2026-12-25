# pystachy: python-int
# math.fsum() of a generator's or a generator expression's ints past 64 bits, in a module whose
# ints promote: each becomes a float as it comes, as CPython's math_fsum converts it, and one too
# large for a float raises there, before the items after it are made (#2256). The list of them
# that was made first raised OverflowError for an int past 64 bits.
import math
from typing import Iterator


def powers(n: int) -> Iterator[int]:
    for k in range(60, 60 + n):
        yield 2 ** k


def huge() -> Iterator[int]:
    yield 2 ** 80
    print("before the huge item")
    yield 2 ** 2000
    print("after the huge item")
    yield 2


print(math.fsum(2 ** k for k in range(60, 70)), math.fsum(powers(10)))
print(math.fsum(x * 10 ** 20 for x in [1, 2, 3]), math.fsum(x for x in [2 ** 64, -(2 ** 64), 1]))
print(math.fsum(x for x in range(5)), math.fsum(x / 3 for x in powers(2)))
g = huge()
for which in range(3):
    try:
        if which == 0:
            print(math.fsum(huge()))
        elif which == 1:
            print(math.fsum(x for x in huge()))
        else:
            print(math.fsum(g))
    except OverflowError as e:
        print("OverflowError", e)
print(list(g))
