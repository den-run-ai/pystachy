# pystachy: dynamic-any
# Documented deviation (#2269), in a module with dynamic Any: a list or dict display types its
# items before it compiles them, and a generator expression among them that is made a value
# and reads a parameter that a later statement binds has the stored generator expression
# around it take the parameter's value, as v0.13.0 did
# (tests/deviations/gen_expression_param_inner_stored.py; v0.14.0-rc.1 rejected these).
# CPython reads the parameter when the generator runs: [[19, 1], [19, 2]] and
# [{1: 19}, {2: 19}].
from collections.abc import Iterator


def total(it: Iterator[int]) -> int:
    return sum(it)


def in_list(n: int) -> list[list[int]]:
    g = ([total(n + z for z in [10]), x] for x in [1, 2])
    n = 9
    return list(g)


def in_dict(n: int) -> list[dict[int, int]]:
    g = ({x: total(n + z for z in [10])} for x in [1, 2])
    n = 9
    return list(g)


print(in_list(5))
print(in_dict(5))
