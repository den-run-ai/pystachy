def f(a, b=2, c=3):
    return a * b * c

rows = [(1,), (1, 4), (1, 4, 5)]
print([f(*r) for r in rows])
