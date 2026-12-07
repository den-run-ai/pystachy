# pystachy: dynamic-any
# A module that opts in, which searches for a value that a program that does not opt in
# (dynany_identity_scope_nan.py) passes it with a list (docs/dynamic-any.md#identity-scope).
from typing import Any


def contains(a: Any, items: Any) -> bool:
    return a in items
