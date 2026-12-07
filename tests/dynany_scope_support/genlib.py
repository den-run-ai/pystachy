# pystachy: dynamic-any
# A module that opts in, which reads generators of numbers that the importing program
# (dynany_identity_scope_generators.py), which does not, made and keeps in its objects' fields
# (docs/dynamic-any.md#identity-scope).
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
