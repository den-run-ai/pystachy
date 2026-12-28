# A stored generator expression that tests a parameter of an optional or union type reads the
# parameter where the generator runs, after the function bound it again (#2265): the test and
# the read it narrows run with no yield between them. Where a for clause follows the test, or
# the function is a generator and the expression tests the parameter, it takes the parameter's
# value (#2269), which is CPython's result once the generator has run before the binding.
from collections.abc import Iterator


def filtered(n: int | None) -> list[int]:
    g = (n + x for x in [1, 2, 3] if n is not None)
    out = [next(g)]
    n = None
    return out + list(g)


def shifted(n: int | None) -> list[int]:
    g = (n + x for x in [1, 2, 3] if n is not None)
    out = [next(g)]
    n = 10
    return out + list(g)


def chosen(n: int | None) -> list[int]:
    g = (n + x if n is not None else -x for x in [1, 2, 3])
    out = [next(g)]
    n = None
    return out + list(g)


def tagged(n: int | str) -> list[str]:
    g = (str(n + x) if isinstance(n, int) else n * x for x in [1, 2, 3])
    out = [next(g)]
    n = "ab"
    return out + list(g)


def both(n: int | None) -> list[int]:
    g = (x for x in [1, 2, 3, 4] if n is not None and x < n)
    n = 3
    return list(g)


def loop_after_filter(n: int | None) -> list[int]:
    g = (n + y for x in [1, 2] if n is not None for y in [10, 20])
    out = list(g)
    n = None
    return out + [-1 if n is None else n]


def generator_owner(n: int | None) -> Iterator[list[int]]:
    g = (n + x for x in [1, 2] if n is not None)
    yield list(g)
    n = None
    yield [-1 if n is None else n]


print(filtered(5), shifted(5))
print(chosen(5))
print(tagged(5))
print(both(None), both(9))
print(loop_after_filter(5), loop_after_filter(None))
print(list(generator_owner(5)))
