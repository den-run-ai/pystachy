# pystachy: dynamic-any
def f(a, b, c):
    return (a, b, c)

rows = [[1, "x", 2.5], ["y", None, 3]]
for r in rows:
    print(f(*r))
