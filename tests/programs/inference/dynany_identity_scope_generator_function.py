# Deliberately no dynamic-any directive: this module does not track numeric identity, and its
# generator of numbers reaches genlib, which opts in, as a function that becomes an Any value there.
# Its promise has room for an item's companion, which this module's code leaves null: each item
# crosses by value, as a new number (docs/dynamic-any.md#identity-scope).
from typing import Iterator
import genlib


def count() -> Iterator[int]:
    a = int("1000")
    yield a
    yield a * 2 + 7


print(genlib.call(count))
