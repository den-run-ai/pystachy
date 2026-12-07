# Documented deviation (docs/dynamic-any.md#identity-scope): a number crosses by value between code
# that tracks numeric identity and code that does not, so the identities CPython keeps across that
# boundary (is, id()) are new objects here; every value is CPython's.
# Deliberately no dynamic-any directive: this module's generators yield one number twice to
# observe, which opts in; their promise leaves each item's companion null, so each item there is
# a new object, as a number this module passes it is.
from typing import Iterator
from observe import observe, nested, pair


def values() -> Iterator[float]:
    value = float("nan")
    yield value
    yield value


def outer() -> Iterator[Iterator[float]]:
    yield values()


def integers() -> Iterator[int]:
    value = int("1000")
    yield value
    yield value


observe(values())
observe(integers())
nested(outer())
g = values()
pair(next(g), next(g))
