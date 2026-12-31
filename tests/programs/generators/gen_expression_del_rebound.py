# A stored generator expression reads a parameter that the function deletes and then binds
# again after the expression, when the generator runs: the new value, also where a test had
# narrowed the parameter (#2269: v0.14.0 rejected these; gen_expression_del.py has the del
# alone).
def rebound(n: int) -> list[int]:
    g = (x + n for x in [1, 2, 3])
    del n
    n = 50
    return list(g)


def narrowed(n: int | None) -> list[int]:
    if n is None:
        return []
    g = (x + n for x in [1, 2])
    del n
    n = 9
    return list(g)


print(rebound(5))
print(narrowed(5))
