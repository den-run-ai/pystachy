# A stored generator expression reads a variable that a later := binds when the generator runs,
# from the function's cell: a parameter or a local, bound by := in a statement, a comprehension,
# a def's default or a lambda's (#2269: each read the value from where the expression is
# written). Where the generator runs before the :=, it reads the value from before.
from collections.abc import Callable


def param_statement(n: int) -> list[int]:
    g = (x + n for x in [1, 2, 3])
    print((n := 100))
    return list(g)


def param_comprehension(n: int) -> list[int]:
    g = (x + n for x in [1, 2, 3])
    ys = [(n := y) for y in [10, 20]]
    return list(g) + ys


def local_comprehension() -> list[int]:
    k = 5
    g = (x + k for x in [1, 2, 3])
    ys = [(k := y) for y in [10, 20]]
    return list(g) + ys


def local_default() -> list[int]:
    k = 5
    g = (x + k for x in [1, 2, 3])

    def h(v: int = (k := 30)) -> int:
        return v

    return list(g) + [h()]


def local_lambda_default() -> list[int]:
    k = 5
    g = (x + k for x in [1, 2, 3])
    h: Callable[[], int] = lambda v=(k := 40): v
    return list(g) + [h()]


def consumed_before(n: int) -> list[int]:
    k = 5
    g = (x + n + k for x in [1, 2, 3])
    r = list(g)
    print((n := 100), [(k := y) for y in [10]])
    return r


def started_between(n: int) -> list[int]:
    g = (x + n for x in [1, 2, 3])
    a = next(g)
    print((n := 100))
    return [a] + list(g)


print(param_statement(5))
print(param_comprehension(5))
print(local_comprehension())
print(local_default())
print(local_lambda_default())
print(consumed_before(5))
print(started_between(5))
