# Every module of a program that uses dynamic Any tracks numeric identity
# (docs/dynamic-any.md#identity-scope): a number keeps its object across modules, as in CPython.
# No dynamic-any directive: this module's generators yield one number twice to observe, which
# opts in: each item keeps its object there.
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
