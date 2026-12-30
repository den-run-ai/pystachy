# Documented deviation (#2269): a stored generator expression reads a parameter that an except
# clause binds, and the generator may run in that clause (the clause names it). The generator
# takes the parameter's value where the expression is written, as for a parameter bound once
# more; CPython reads the exception when the generator runs, and prints ['v1', 'v2']. Where the
# generator runs only outside such clauses, it reads the parameter then, raising CPython's
# NameError after the clause: tests/programs/generators/gen_expression_except_as.py. See
# docs/language/compatibility.md ("Stored generator expressions").
def during(n: int) -> list[str]:
    g = (str(n) + str(x) for x in [1, 2])
    try:
        raise ValueError("v")
    except ValueError as n:
        return list(g)


print(during(5))
