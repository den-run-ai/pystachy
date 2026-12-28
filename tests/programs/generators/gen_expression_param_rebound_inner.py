# A stored generator expression that holds another generator expression still reads a parameter
# which a later statement binds when it runs, as CPython's does (#2265), where the inner one
# takes nothing of it: it names the parameter only in its first iterable, which the outer
# generator evaluates, or a consumer iterates it in place (sum(), sorted(), a lambda that
# does). v0.14.0-rc.1 compiled these so; a first cut of rc.2 took the value from where the
# expression is written, as it still does for an inner one that is made a value and reads the
# parameter in its own code (tests/deviations/gen_expression_param_inner_stored.py).
# A generator expression that is another's first iterable, or an argument of the zip() or
# enumerate() call that is, starts no sooner than that one, so it reads the parameter as that
# one does where neither can start before the binding (chained, zipped, enumerated).
from collections.abc import Iterator


class Node:
    def __init__(self, v: int) -> None:
        self.v = v


def first_iterable(n: int) -> list[list[int]]:
    g = ((y for y in range(n)) for x in [1])
    n = 3
    return [list(h) for h in g]


def first_slice(n: int, xs: list[int]) -> list[list[int]]:
    g = ((y for y in xs[:n]) for x in [1, 2])
    n = 3
    return [list(h) for h in g]


def first_nested(n: int) -> list[list[list[int]]]:
    g = (((z for z in range(y)) for y in range(n)) for x in [1])
    n = 3
    return [[list(i) for i in h] for h in g]


def first_started(n: int) -> list[list[int]]:
    g = ((y for y in range(n)) for x in [1, 2])
    out = [list(next(g))]
    n = 3
    return out + [list(h) for h in g]


def summed(n: int) -> list[int]:
    g = (sum(n + x + y for y in [10, 20]) for x in [1, 2])
    out = [next(g)]
    n = 9
    return out + list(g)


def consumers(n: int) -> list[str]:
    g = (",".join(str(n + y) for y in sorted(n + z for z in [x, 0])) for x in [1, 2])
    n = 9
    return list(g)


def in_lambda(n: int) -> list[int]:
    g = ((lambda: max(n + x + y for y in [10, 20]))() for x in [1, 2])
    n = 9
    return list(g)


def optional_inner(n: int | None) -> list[int]:
    g = (sum(n + y for y in [x, 10] if n is not None) for x in [1, 2])
    out = [next(g)]
    n = None
    return out + list(g)


def class_inner(n: Node | None) -> list[int]:
    g = (sum(n.v + y for y in [x, 10] if n is not None) for x in [1, 2])
    out = [next(g)]
    n = Node(7)
    return out + list(g)


def generator_owner(n: int) -> Iterator[int]:
    g = (sum(n + y for y in range(x)) for x in [1, 2, 3])
    yield next(g)
    n = 10
    yield from g


def chained(n: int | None) -> Iterator[list[int]]:
    g = ((0 if n is None else n) + x for x in ((0 if n is None else n) + y for y in [1, 2]))
    n = 9
    yield list(g)


def zipped(n: int | None) -> list[int]:
    g = (a + b + (0 if n is None else n) for a, b in zip((n + x for w in [1] if n is not None for x in [1, 2]), [10, 20]))
    n = 100
    return list(g)


def enumerated(n: int | None) -> list[int]:
    g = (i + a + (0 if n is None else n) for i, a in enumerate(n + x for w in [1] if n is not None for x in [1, 2]))
    n = 100
    return list(g)


print(first_iterable(1), first_slice(1, [5, 6, 7, 8]))
print(first_nested(1), first_started(1))
print(summed(5), consumers(5), in_lambda(5))
print(optional_inner(5), class_inner(Node(1)))
print(list(generator_owner(1)), list(chained(5)), zipped(5), enumerated(5))
