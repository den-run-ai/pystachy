# Documented deviation (#2269): a stored generator expression takes the value of a parameter
# that a later statement binds from where the expression is written, as v0.13.0 did, where it
# holds a generator expression that is itself made a value (yielded, passed to a function,
# iterated by a for clause) and reads the parameter in its own code: such a one takes the
# variables of its own function only. Every stored generator expression of the function then
# takes that parameter's value, also where a lambda keeps the parameter in a cell
# (beside_kept) and where the compiler types the inner one before it compiles it (typed_first,
# typed_source: v0.14.0-rc.1 rejected all of these). CPython reads the parameter when each
# generator runs: [[5], [5, 6]], [5, 11], [5, 5, 6], ([6, 7], [[5], [5, 6]]),
# ([6, 7], [[5], [5, 6]], 5), [49.0, 49.0] and [(20, 30), (20, 30)].
import math
from collections.abc import Callable, Iterator


def total(it: Iterator[int]) -> int:
    return sum(it)


def ftotal(it: Iterator[float]) -> float:
    return sum(it)


def aslist(it: Iterator[int]) -> list[int]:
    return list(it)


def yielded(k: int) -> list[list[int]]:
    g = ((y + k for y in range(x)) for x in [1, 2])
    k = 5
    return [list(h) for h in g]


def passed(k: int) -> list[int]:
    g = (total(y + k for y in range(x)) for x in [1, 2])
    k = 5
    return list(g)


def for_clause(k: int) -> list[int]:
    g = (v for x in [1, 2] for v in (y + k for y in range(x)))
    k = 5
    return list(g)


def beside(k: int) -> tuple[list[int], list[list[int]]]:
    a = (k + x for x in [1, 2])
    b = ((y + k for y in range(x)) for x in [1, 2])
    k = 5
    return list(a), [list(h) for h in b]


def beside_kept(k: int) -> tuple[list[int], list[list[int]], int]:
    get: Callable[[], int] = lambda: k
    a = (k + x for x in [1, 2])
    b = ((y + k for y in range(x)) for x in [1, 2])
    k = 5
    return list(a), [list(h) for h in b], get()


def typed_first(n: int) -> list[float]:
    g = (math.fsum(ftotal(n + z + 0.5 for z in [y]) for y in [10, 20]) for x in [1, 2])
    n = 9
    return list(g)


def typed_source(n: int) -> list[tuple[int, ...]]:
    g = (tuple(v + 1 for v in aslist(n + z for z in [10, 20])) for x in [1, 2])
    n = 9
    return list(g)


print(yielded(1))
print(passed(1))
print(for_clause(1))
print(beside(1))
print(beside_kept(1))
print(typed_first(5))
print(typed_source(5))
