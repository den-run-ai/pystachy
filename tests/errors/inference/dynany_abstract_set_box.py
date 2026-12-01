# error: an AbstractSet[Any] cannot become an Any value: it is a set or a frozenset, which its type does not tell (make it a set[Any] or a frozenset[Any])
# pystachy: dynamic-any
# An AbstractSet's value is a set or a frozenset, whose boxes differ: which one it is, its type
# does not tell (#775; CPython prints 1)
from collections.abc import Set as AbstractSet
from typing import Any


def view(s: AbstractSet[Any]) -> Any:
    return s


print(len(view(frozenset([1]))))
