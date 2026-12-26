# pystachy: dynamic-any
# In a module that opts in to dynamic Any, a stored generator expression reads a rebound parameter
# where it runs (#2265): an Any parameter, an unannotated one given an Any argument, and an
# unannotated one bound again to a value of its type. A parameter that an Any value makes dynamic
# after the generator has run is unchanged.
from typing import Any


def pick(v: Any) -> Any:
    return v


def annotated(n: Any) -> list[str]:
    g = (str(x) + str(n) for x in [1, 2, 3])
    n = "s"
    return list(g)


def unannotated(n):
    g = (x + n for x in [1, 2, 3])
    n = 100
    return list(g)


def any_argument(n):
    g = (str(x) + str(n) for x in [1, 2, 3])
    n = "t"
    return list(g)


def widened_after_use(n):
    g = (x + n for x in [1, 2, 3])
    out = list(g)
    n = pick("s")
    return [out, n]


print(annotated(5))
print(unannotated(5))
print(any_argument(pick(5)))
print(widened_after_use(5))
