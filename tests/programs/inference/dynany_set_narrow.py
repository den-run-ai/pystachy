# pystachy: dynamic-any
# Sets and frozensets held in Any values at typed boundaries (#775): isinstance() narrows a local
# to set[Any] or frozenset[Any], whose typed operations then work on the same set; a set[Any] or
# frozenset[Any] annotation takes the box's set itself; a typed set of Any values flows into Any
# without a copy; and type(x) compares with set and frozenset as CPython's does.
from typing import Any


def describe(x: Any) -> str:
    if isinstance(x, set):
        x.add(0)
        return "set of " + str(len(x))
    if isinstance(x, frozenset):
        return "frozenset of " + str(len(x | {99}))
    if isinstance(x, (list, tuple)):
        return "sequence"
    return type(x).__name__


def count(x: set[Any]) -> int:
    x.discard(1)
    return len(x)


def keep(x: frozenset[Any]) -> frozenset[Any]:
    return x


s: Any = {1, 2}
f: Any = frozenset({3})
print(describe(s), describe(f), describe([1]), describe(7), s)
print(count(s), s, keep(f) is f)
typed: set[Any] = {5, "a"}
boxed: Any = typed
boxed.add(6)
print(len(typed), boxed is typed, 6 in typed)
print(type(s) is set, type(f) is set, type(f) is frozenset, type(s) == type(typed), type(boxed) is type(s))
