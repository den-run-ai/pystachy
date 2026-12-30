# A stored generator expression reads a variable that an except clause binds after the
# expression when the generator runs: bound again after the clause, the new value; a local
# unbound by the clause, CPython's NameError; the function's own read in between, its
# UnboundLocalError (#2269: v0.14.0 rejected these; gen_expression_except_as.py has a
# parameter's clause alone).
def rebound(n: int) -> list[int]:
    g = (x + n for x in [1, 2])
    try:
        raise KeyError("k")
    except KeyError as n:
        print(type(n).__name__)
    n = 40
    return list(g)


def local_after() -> list[int]:
    k = 3
    g = (x * k for x in [1, 2])
    try:
        raise ValueError("v")
    except ValueError as k:
        print(type(k).__name__)
    try:
        return list(g)
    except NameError as e:
        print("NameError", e)
        return []


def owner_read(n: int) -> list[int]:
    g = (x + n for x in [1, 2])
    try:
        raise ValueError("v")
    except ValueError as n:
        print(type(n).__name__)
    try:
        print(n)
    except UnboundLocalError as e:
        print("UnboundLocalError", e)
    n = 3
    return list(g)


print(rebound(5))
print(local_after())
print(owner_read(5))
