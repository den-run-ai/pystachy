# Deliberately no dynamic-any directive: this module does not track numeric identity, and its
# generator of numbers reaches genlib, which opts in, from __iter__ of an object that becomes an Any value there.
# Its promise has room for an item's companion, which this module's code leaves null: each item
# crosses by value, as a new number (docs/dynamic-any.md#identity-scope).
from typing import Iterator
import genlib


class Seq:
    def __init__(self, n: int) -> None:
        self.n = n

    def __iter__(self) -> Iterator[float]:
        a = self.n + 0.25
        yield a
        yield a * 1000


print(genlib.iterate(Seq(5)))
