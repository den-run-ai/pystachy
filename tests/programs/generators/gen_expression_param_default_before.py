# A parameter that the function binds before a stored generator expression, or in a branch that
# the expression's is the alternative of, is not bound again while the generator runs: the
# generator takes its value. One bound after the expression is read where the generator runs
# (#2265), also beside one bound before it.
def normalized(n: int | None = None) -> list[int]:
    if n is None:
        n = 5
    g = (x + n for x in [1, 2, 3])
    return list(g)


def branches(n: int, c: bool) -> list[int]:
    if c:
        n = 10
        return [n]
    else:
        g = (x + n for x in [1, 2, 3])
        return list(g)


def mixed(n: int | None = None, k: int = 1) -> list[int]:
    if n is None:
        n = 5
    g = (x * k + n for x in [1, 2, 3])
    k = 100
    return list(g)


print(normalized())
print(normalized(7))
print(branches(5, True), branches(5, False))
print(mixed())
print(mixed(7, 2))
