# A stored generator expression reads a parameter that the function deletes after the
# expression when the generator runs: after the del, CPython's NameError for a free variable;
# before it, the value. The function keeps the parameter's "is bound" flag in its cell, which
# the generator tests (#2269: each read the value from where the expression is written; a
# parameter bound again after its del is in gen_expression_del_rebound.py, the local forms in
# gen_expression_del_local.py).
from collections.abc import Iterator


def after(n: int) -> list[int]:
    g = (x + n for x in [1, 2, 3])
    del n
    return list(g)


def before(n: int) -> list[int]:
    g = (x + n for x in [1, 2, 3])
    r = list(g)
    del n
    return r


def between(n: int) -> list[int]:
    g = (x + n for x in [1, 2, 3])
    a = next(g)
    del n
    try:
        return [a] + list(g)
    except NameError as e:
        print("NameError", e)
        return [a]


def branch(n: int, drop: bool) -> list[int]:
    g = (x + n for x in [1, 2])
    if drop:
        del n
    return list(g)


def owner(n: int) -> Iterator[list[int]]:
    g = (x + n for x in [1, 2])
    yield [0]
    del n
    try:
        yield list(g)
    except NameError as e:
        print("NameError", e)
        yield []


try:
    print(after(5))
except NameError as e:
    print("NameError", e)
print(before(5))
print(between(5))
print(branch(5, False))
try:
    print(branch(5, True))
except NameError as e:
    print("NameError", e)
print(list(owner(5)))
