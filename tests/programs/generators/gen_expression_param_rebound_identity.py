# pystachy: dynamic-any
# A stored generator expression that reads a rebound parameter as it starts (see
# gen_expression_param_rebound_started.py) reads the one object that the function holds: a
# number that crosses into Any there is the object that the function's own read gives, so `is`
# and a container's identity shortcut agree with CPython.
from collections.abc import Iterator
from typing import Any


def same(a: Any, b: Any) -> bool:
    return a is b


def optional_float(n: float | None, m: float | None) -> list[str]:
    g = (str(n) + str(same(n, m)) for x in [1] if n is not None for y in [1, 2])
    n = m
    return list(g)


def optional_int(n: int | None, m: int | None) -> list[bool]:
    g = (same(n, m) for x in [1] if n is not None for y in [1, 2])
    n = m
    return list(g)


def member(n: float | None, m: float | None, xs: list[Any]) -> list[bool]:
    g = (n in xs for x in [1] if n is not None for y in [1, 2])
    n = m
    xs.append(n)
    return list(g)


def yielded(n: float | None, m: float | None) -> list[bool]:
    g = (n for x in [1] if n is not None for y in [1, 2])
    n = m
    kept: Any = n
    return [same(v, kept) for v in g]


def owner_first(n: float | None, m: float | None) -> list[bool]:
    g = (same(n, m) for x in [1] if n is not None for y in [1, 2])
    n = m
    seen: Any = n
    out = [same(seen, m)]
    out.extend(g)
    return out


def note(xs: list[Any], v: Any) -> int:
    xs.append(v)
    return 0


def generator_first(n: float | None, m: float | None, xs: list[Any]) -> list[bool]:
    # (the generator's read crosses into Any before the function's own)
    g = (note(xs, n) == 0 for x in [1] if n is not None for y in [1, 2])
    n = m
    r = list(g)
    kept: Any = n
    return r + [same(xs[0], kept), same(xs[0], xs[1])]


def union_first(n: int | str, m: int | str, xs: list[Any]) -> list[Any]:
    g = (note(xs, n) + n + y for x in [1] if isinstance(n, int) for y in [1, 2])
    n = m
    r: list[Any] = []
    for v in g:
        r.append(v)
    kept: Any = n
    r.append(same(xs[0], kept))
    r.append(same(xs[0], xs[1]))
    return r


def generator_owner(n: float | None, m: float | None) -> Iterator[list[bool]]:
    g = (0.0 if n is None else n for y in [1, 2])
    yield [False]
    n = m
    kept: Any = n
    yield [same(v, kept) for v in g]


big = 10 ** 15
print(optional_float(1.5, 2.5 * 7.0), optional_float(None, 2.5 * 7.0), optional_float(1.5, None))
print(optional_int(5, big), optional_int(None, big * 3), optional_int(5, None))
print(member(1.0, float("nan"), [1.0]))
print(yielded(1.0, 2.5 * 3.0))
print(owner_first(1.0, 2.5 * 5.0))
print(generator_first(1.0, 2.5 * 3.0, []), union_first(1, big * 5, []), union_first("a", big * 7, []))
print(list(generator_owner(1.0, 2.5 * 9.0)))
