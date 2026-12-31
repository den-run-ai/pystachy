# A stored generator expression reads a parameter that an except clause binds after the
# expression when the generator runs: after the clause, which unbinds it, CPython's NameError for
# a free variable, also where the clause binds it at its own type; before it, or where the clause
# does not run, the value. The function keeps the parameter's "is bound" flag in its cell, which
# the generator tests (#2269: each read the value from where the expression is written; a
# generator that may run in the clause is tests/deviations/gen_expression_except_as_during.py,
# a binding after the clause and a local's form gen_expression_except_as_rebound.py, nested
# clauses gen_expression_except_as_nested.py).
def after(n: int) -> list[int]:
    g = (x + n for x in [1, 2])
    try:
        raise ValueError("v")
    except ValueError as n:
        print(type(n).__name__)
    try:
        return list(g)
    except NameError as e:
        print("NameError", e)
        return []


def before(n: int) -> list[int]:
    g = (x + n for x in [1, 2])
    r = list(g)
    try:
        raise ValueError("v")
    except ValueError as n:
        print(type(n).__name__)
    return r


def not_raised(n: int) -> list[int]:
    g = (x + n for x in [1, 2])
    try:
        print("ok")
    except ValueError as n:
        print(type(n).__name__)
    return list(g)


def same_type_after(n: Exception) -> list[str]:
    g = (str(x) + type(n).__name__ for x in [1, 2])
    try:
        raise ValueError("v")
    except ValueError as n:
        print(type(n).__name__)
    try:
        return list(g)
    except NameError as e:
        print("NameError", e)
        return []


print(after(5))
print(before(5))
print(not_raised(5))
print(same_type_after(KeyError("q")))
