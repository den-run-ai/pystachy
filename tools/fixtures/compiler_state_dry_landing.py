# pystachy: dynamic-any
# math.fsum() types this generator expression in a dry run. Its loop owns the generator, so it has
# a landing block of its own, and a check built under it keys a raise block by that block.
import math
from typing import Iterator


def ints(n: int) -> Iterator[int]:
    for i in range(n):
        yield i * 3


print(math.fsum(x for x in ints(4)))
try:
    print(int("7"))
except ValueError as e:
    print("ValueError", e)
