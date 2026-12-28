# Documented deviation (#2269): a stored generator expression whose own test of a parameter may
# be out of date where it reads the parameter (see gen_expression_param_narrowed_early.py) reads
# the parameter when it runs only where it cannot start before the statement that binds the
# parameter has run. Where the function names the generator before then, gives it two names, or
# binds the parameter once more by := (in a comprehension, in a nested function's default), the
# generator takes the value from where the expression is written. CPython reads the parameter
# when the generator runs: [6, 12], [6, 12], [11, 102, 100] and [11, 22, 20].
def named_before(n: int | str) -> list[int]:
    g = (n + y for x in [1] if isinstance(n, int) for y in [1, 2])
    a = next(g)
    n = 10
    return [a] + list(g)


def two_names(n: int | str) -> list[int]:
    g = h = (n + y for x in [1] if isinstance(n, int) for y in [1, 2])
    a = next(h)
    n = 10
    return [a] + list(g)


def bound_twice(n: int | None) -> list[int]:
    g = (n + y for x in [1] if n is not None for y in [1, 2])
    n = 10
    a = next(g)
    ys = [(n := v) for v in [100]]
    return [a] + list(g) + ys


def bound_in_default(n: int | None) -> list[int]:
    g = (n + y for x in [1] if n is not None for y in [1, 2])
    n = 10
    a = next(g)

    def h(k: int = (n := 20)) -> int:
        return k

    return [a] + list(g) + [h()]


print(named_before(5))
print(two_names(5))
print(bound_twice(5))
print(bound_in_default(5))
