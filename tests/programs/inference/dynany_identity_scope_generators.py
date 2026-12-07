# Deliberately no dynamic-any directive: this module does not track numeric identity, and its
# generator of numbers reaches genlib, which opts in, only in a field of an object that becomes an
# Any value there. Such an object crosses the split as itself, and the generator's items by value:
# its promise has room for an item's companion, which this module's code leaves null
# (docs/dynamic-any.md#identity-scope).
from typing import Iterator
import genlib


def count(n: int) -> Iterator[int]:
    for i in range(n):
        yield i * 1000 + 7


class Holder:
    def __init__(self, it: Iterator[int]) -> None:
        self.it = it


print(genlib.first(Holder(count(3))))
