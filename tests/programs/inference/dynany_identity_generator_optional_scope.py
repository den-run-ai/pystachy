# Every module of a program that uses dynamic Any tracks numeric identity
# (docs/dynamic-any.md#identity-scope): a number keeps its object across modules, as in CPython.
# No dynamic-any directive: this module's generators yield one number twice to observe, which
# opts in: each item keeps its object there.
from typing import Iterator
from observe import observe, nested, pair
from producer import values, integers


def outer() -> Iterator[Iterator[float | None]]:
    yield values()


observe(values())
observe(integers())
nested(outer())
g = values()
first = next(g)
print("middle", next(g) is None)
pair(first, next(g))
