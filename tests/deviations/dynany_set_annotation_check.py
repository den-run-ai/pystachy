# Documented deviation (docs/dynamic-any.md): in a module that compiles typing.Any as dynamic
# values, a set[Any] or frozenset[Any] annotation that takes an Any value checks that it holds a
# set, or a frozenset: TypeError where CPython, which does not check annotations, goes on (here it
# would print 2 and frozenset({3}), and then raise AttributeError for the frozenset's discard).
# pystachy: dynamic-any
from typing import Any


def count(x: set[Any]) -> int:
    x.discard(1)
    return len(x)


def keep(x: frozenset[Any]) -> frozenset[Any]:
    return x


s: Any = {1, 2, 3}
f: Any = frozenset({3})
print(count(s))
try:
    print(keep(s))
except TypeError as err:
    print("TypeError:", err)
print(count(f))
