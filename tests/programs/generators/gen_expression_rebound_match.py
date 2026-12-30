# A stored generator expression reads a variable that a later match statement's capture binds
# when the generator runs, from the function's cell: a parameter or a local, captured by a name,
# in a sequence or mapping pattern, by an or pattern's as, or bound by := in a guard (#2269:
# each read the value from where the expression is written). A case that does not match binds
# nothing.
def capture(n: int) -> list[int]:
    g = (x + n for x in [1, 2, 3])
    match 100:
        case n:
            pass
    return list(g)


def sequence(n: int) -> list[int]:
    g = (x + n for x in [1, 2, 3])
    match (200, 1):
        case (n, 1):
            pass
    return list(g)


def mapping_local() -> list[int]:
    k = 5
    g = (x + k for x in [1, 2, 3])
    match {"k": 300}:
        case {"k": k}:
            pass
    return list(g)


def as_local() -> list[int]:
    k = 5
    g = (x + k for x in [1, 2, 3])
    match 400:
        case 400 | 401 as k:
            pass
    return list(g)


def guard(n: int) -> list[int]:
    g = (x + n for x in [1, 2, 3])
    match 1:
        case 1 if (n := 500) > 0:
            pass
    return list(g)


def unmatched(n: int) -> list[int]:
    g = (x + n for x in [1, 2, 3])
    match 1:
        case 2 as n:
            pass
        case _:
            pass
    return list(g)


print(capture(5))
print(sequence(5))
print(mapping_local())
print(as_local())
print(guard(5))
print(unmatched(5))
