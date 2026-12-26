# A stored generator expression's filter, and its later iterables, read a parameter where the
# generator runs, after the function bound it again (#2265). Its first iterable is evaluated
# where the expression is.
def filtered(n: int) -> list[int]:
    g = (x for x in [1, 2, 3] if x != n)
    n = 2
    return list(g)


def inner_iterable(n: int) -> list[int]:
    g = (x * 10 + y for x in range(n) for y in range(n))
    n = 3
    return list(g)


print(filtered(5))
print(inner_iterable(2))
