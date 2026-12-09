# pystachy: dynamic-any
# A set of Any values takes another Any value's elements, boxes the collector must scan, into its
# own table (update, symmetric_difference_update, union) or a new set's (intersection,
# symmetric_difference, frozenset()). Each function gives only a count and a membership test, so
# that tools/test_lean_gc.py's corruption of a set's kind meets the write alone.
from typing import Any


def merged(x: Any) -> tuple[int, bool]:
    s: set[Any] = set()
    s.update(x)
    return len(s), "cc" in s


def toggled(x: Any) -> tuple[int, bool]:
    s: set[Any] = set()
    s.symmetric_difference_update(x)
    return len(s), "cc" in s


def joined(x: Any, y: Any) -> tuple[int, bool]:
    s: set[Any] = set()
    u = s.union(x, y)
    return len(u), "dd" in u


def common(x: Any) -> tuple[int, bool]:
    s: set[Any] = set()
    u = s.intersection(x)
    return len(u), "cc" in u


def flipped(x: Any) -> tuple[int, bool]:
    s: set[Any] = set()
    u = s.symmetric_difference(x)
    return len(u), "eeee" in u


def frozen(x: Any) -> tuple[int, bool]:
    u = frozenset(x)
    return len(u), "dd" in u


words: Any = ["b" * 3, "c" * 2]
others: Any = {"d" * 2}
table: Any = {"e" * 4: 1}
for made in [merged(words), merged(others), merged(table), toggled(words), toggled(table), joined(words, others),
             common(words), flipped(words), flipped(table), frozen(words), frozen(others)]:
    print(made)
