# A parameter that a lambda takes is in a cell already: a stored generator expression reads the
# cell where it runs, as the lambda does, after the function bound the parameter again (#2265).
def shared(n: int) -> list[int]:
    read = lambda: n
    g = (x + n for x in [1, 2, 3])
    n = 100
    return list(g) + [read()]


print(shared(5))
