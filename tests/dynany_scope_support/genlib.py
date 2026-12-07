# pystachy: dynamic-any
# A module that opts in, which reads generators of numbers that the importing programs
# (dynany_identity_scope_generator*.py), which do not, made: kept in their objects' fields, or
# from their functions, methods and __iter__ called as Any values (docs/dynamic-any.md#identity-scope).
from typing import Any


def first(x: Any) -> int:
    g = x.it
    return next(g) + next(g)


def nested(x: Any) -> list[int]:
    a = x.inner.it
    b = x.opt
    return [next(a), next(b), next(a)]


def held(x: Any) -> int:
    return next(x.base.it)


def call(f: Any) -> list[int]:
    g = f()
    return [next(g), next(g)]


def call_method(o: Any) -> int:
    g = o.items()
    return next(g) + next(g)


def iterate(o: Any) -> list[float]:
    out: list[float] = []
    for x in o:
        out.append(x * 2)
    return out
