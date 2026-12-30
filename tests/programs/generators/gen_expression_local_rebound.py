# A stored generator expression reads a local that the function may bind again after the
# expression when the generator runs, from the function's cell, as CPython does: bound by an
# assignment, +=, a with statement, a for loop (also around the expression), in a try statement,
# twice before the expression, or after a yield of a generator function (#2269; v0.14.0 rejected
# each). One whose test of the local may be out of date reads it once, as it starts, where it
# can only start once the local is bound for the last time.
import contextlib
from collections.abc import Iterator


def assigned() -> list[int]:
    k = 2
    g = (x * k for x in [1, 2])
    k = 3
    return list(g)


def augmented() -> list[int]:
    k = 2
    g = (x * k for x in [1, 2])
    k += 10
    return list(g)


def with_target() -> list[int]:
    k = 2
    g = (x * k for x in [1, 2])
    with contextlib.nullcontext(7) as k:
        pass
    return list(g)


def loop_after() -> list[int]:
    k = 2
    g = (x * k for x in [1, 2])
    for k in [4, 5]:
        pass
    return list(g)


def loop_around() -> list[list[int]]:
    gs: list[Iterator[int]] = []
    for k in [1, 2, 3]:
        gs.append(x * k for x in [1, 2])
    return [list(g) for g in gs]


def in_try(fail: bool) -> list[int]:
    k = 2
    g = (x * k for x in [1, 2])
    try:
        if fail:
            raise ValueError("no")
        k = 6
    except ValueError:
        k = 8
    return list(g)


def twice_before() -> list[int]:
    k = 2
    k = 3
    g = (x * k for x in [1, 2])
    return list(g)


def owner() -> Iterator[list[int]]:
    k = 2
    g = (x * k for x in [1, 2])
    yield [0]
    k = 9
    yield list(g)


def tested_once() -> list[int]:
    k: int | None = 1
    g = (k + y for x in [1] if k is not None for y in [1, 2])
    k = 10
    return list(g)


def interleaved() -> list[int]:
    k = 2
    g = (x * k for x in [1, 2, 3])
    a = next(g)
    k = 5
    b = next(g)
    k = 7
    return [a, b] + list(g)


print(assigned())
print(augmented())
print(with_target())
print(loop_after())
print(loop_around())
print(in_try(False), in_try(True))
print(twice_before())
print(list(owner()))
print(tested_once())
print(interleaved())
