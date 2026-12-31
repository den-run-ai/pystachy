# A stored generator expression reads a variable that except clauses bind after the expression
# when the generator runs: nested clauses, or a del in the clause, unbind it at their end, so a
# later read raises CPython's NameError (#2269: v0.14.0 rejected these;
# gen_expression_except_as.py has a single clause).
def nested(n: int) -> list[int]:
    g = (x + n for x in [1, 2])
    try:
        raise ValueError("v")
    except ValueError as n:
        try:
            raise KeyError("k")
        except KeyError as n:
            print(type(n).__name__)
    try:
        return list(g)
    except NameError as e:
        print("NameError", e)
        return []


def nested_inner_only(n: int) -> list[int]:
    g = (x + n for x in [1, 2])
    try:
        raise ValueError("v")
    except ValueError as n:
        print(type(n).__name__)
    n = 7
    try:
        raise KeyError("k")
    except KeyError as n:
        print(type(n).__name__)
    n = 9
    return list(g)


def del_in_clause(n: int) -> list[int]:
    g = (x + n for x in [1, 2])
    try:
        raise ValueError("v")
    except ValueError as n:
        del n
    try:
        return list(g)
    except NameError as e:
        print("NameError", e)
        return []


print(nested(5))
print(nested_inner_only(5))
print(del_in_clause(5))
