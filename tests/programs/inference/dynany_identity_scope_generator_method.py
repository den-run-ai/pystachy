# Deliberately no dynamic-any directive: this module does not track numeric identity, and its
# generator of numbers reaches genlib, which opts in, from a method of an object that becomes an Any value there.
# Its promise has room for an item's companion, which this module's code leaves null: each item
# crosses by value, as a new number (docs/dynamic-any.md#identity-scope).
from typing import Iterator
import genlib


class Box:
    def __init__(self, n: int) -> None:
        self.n = n

    def items(self) -> Iterator[int]:
        a = self.n + 1000
        yield a
        yield a + 1


print(genlib.call_method(Box(5)))
