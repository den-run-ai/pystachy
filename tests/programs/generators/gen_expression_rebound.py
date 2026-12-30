# A stored generator expression reads a local that the function binds again after the expression
# when it runs, from the function's cell (#2269; v0.14.0 rejected it).
def scale(xs: list[int]) -> list[int]:
    k = 2
    g = (x * k for x in xs)
    k = 3
    return list(g)


print(scale([1, 2]))
