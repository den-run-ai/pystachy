# pystachy: dynamic-any
# In a module that opts in to dynamic Any, a display of mixed items where a union of typed lists
# or dicts is expected (an annotation, or the result of a template that returns the display) is
# the list or dict of the member its items make, as in a module that does not opt in: a list of
# int | float, which is one of them, not a list of Any values, which none of them takes
from typing import Any


def pair(a, b):
    return [a, b]


def entry(k, a, b):
    return {k: a, "other": b}


ys: list[int | float] | list[str] = [1, 2.5]
print(ys, type(ys[0]).__name__, type(ys[1]).__name__)
zs: list[int | float] | list[int | float | str] | None = pair(3, 4.5)
print(zs)
ds: dict[str, int | float] | dict[str, str] = {"a": 1, "b": 2.5}
print(ds)
es: dict[str, int | float] | dict[str, bytes] = entry("k", 7, 0.5)
print(es)
loose: Any = pair(1, "one")
loose.append(None)
print(loose)
print(len(ys), len(zs) if zs is not None else 0, len(ds), len(es))
