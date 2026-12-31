# A stored generator expression reads a local that the function deletes after the expression
# when the generator runs: CPython's NameError for a free variable after the del, the value of
# each binding before it, also where a loop binds and deletes the local each time (#2269:
# v0.14.0 rejected these; the parameter's forms are in gen_expression_del.py).
def deleted() -> list[int]:
    k = 5
    g = (x * k for x in [1, 2])
    del k
    return list(g)


def in_loop() -> list[int]:
    out: list[int] = []
    for i in range(2):
        k = i * 10
        g = (x + k for x in [1, 2])
        out.extend(g)
        del k
    return out


try:
    print(deleted())
except NameError as e:
    print("NameError", e)
print(in_loop())
