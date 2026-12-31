def f(a, b=None):
    if b is None:
        b = a * 2
    return a + b

print(f(1), f(1, 1), f("x"), f("x", "y"))
