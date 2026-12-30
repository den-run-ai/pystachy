# Documented deviation (#2269): a stored generator expression reads a parameter that its function
# tested for None where the expression is written and passes it to a parameter annotated int;
# meanwhile the function bound the parameter to None. Pystachy tests the value again where it is
# read and raises TypeError, where CPython passes None on and double()'s * raises TypeError with
# its own message; see docs/language/compatibility.md ("A closure's stale test"). Where the
# function binds another int, the read passes it on:
# tests/programs/generators/gen_expression_narrowed_rebound.py.
def double(a: int) -> int:
    return a * 2


def call_after_none(n: int | None) -> list[int]:
    if n is None:
        return []
    g = (double(n) + x for x in [1, 2, 3])
    n = None
    return list(g)


try:
    print(call_after_none(5))
except TypeError as e:
    print("TypeError", e)
