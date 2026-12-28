# Documented deviation (#2269): each stored generator expression decides for itself, and for
# each parameter, whether it reads a parameter that a later statement binds when it runs, as
# CPython does, or takes its value where the expression is written, as v0.13.0 did. One that
# iterates another may so read 100 where the other took 5 (chain, held: the first's for clause
# follows an if clause that tests the parameter, and code reaches it before the binding), and
# one may read one parameter late and take another's value (two_parameters). An expression
# that is an argument of the zip() or enumerate() call another one iterates first starts with
# that one; a function of the program's with such a name may start it sooner, and it then
# holds the value the parameter had there (renamed).
# CPython prints [201, 202, 203], [11, 202, 203], [6, 111, 112] and [106, 202, 203]; v0.13.0
# printed [11, 12, 13], [11, 12, 13], [6, 7, 8] and [11, 12, 13].
from collections.abc import Iterator


def rest(first: int, a: Iterator[int]) -> Iterator[int]:
    yield first
    yield from a


def prime(a: Iterator[int]) -> Iterator[int]:
    first = next(a)
    return rest(first, a)


def chain(n: int | None) -> list[int]:
    a = (n + x for w in [1] if n is not None for x in [1, 2, 3])
    b = (v + (0 if n is None else n) for v in a)
    n = 100
    return list(b)


def held(n: int | None) -> list[int]:
    g = (v + (0 if n is None else n) for v in (n + x for w in [1] if n is not None for x in [1, 2, 3]))
    first = next(g)
    n = 100
    return [first] + list(g)


def two_parameters(n: int | None, k: int) -> list[int]:
    g = (k + n + y for x in [1] if n is not None for y in [1, 2, 3])
    first = next(g)
    n = 9
    k = 100
    return [first] + list(g)


def renamed(n: int | None) -> list[int]:
    zip = prime
    g = (v + (0 if n is None else n) for v in zip((n + x for w in [1] if n is not None for x in [1, 2, 3])))
    n = 100
    return list(g)


print(chain(5))
print(held(5))
print(two_parameters(5, 0))
print(renamed(5))
