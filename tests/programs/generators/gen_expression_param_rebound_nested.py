# A stored generator expression that holds another generator expression takes the value of a
# parameter that the function binds again later, which the inner one reads in its own code
# (#2269): made a value where the outer one runs, the inner one takes only the variables of
# that generator. One that sum() iterates in place, a comprehension or a lambda in a stored
# generator expression reads the parameter where the generator runs (#2265).
def inner_stored(k: int) -> list[list[int]]:
    g = ((y + k for y in range(x)) for x in [1, 2])
    out = [list(h) for h in g]
    k = 5
    return out + [[k]]


def inner_summed(k: int) -> list[int]:
    g = (sum(y + k for y in range(x)) for x in [1, 2])
    out = list(g)
    k = 5
    return out + [k]


def inner_list(k: int) -> list[int]:
    g = (len([y + k for y in range(x + k)]) for x in [1, 2])
    k = 5
    return list(g)


def inner_lambda(k: int) -> list[int]:
    g = ((lambda y: y + k)(x) for x in [1, 2])
    k = 5
    return list(g)


print(inner_stored(1))
print(inner_summed(1))
print(inner_list(1))
print(inner_lambda(1))
