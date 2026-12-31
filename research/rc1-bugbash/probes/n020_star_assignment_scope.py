def f():
    a, *b = "xyz"
    *c, d = [1, 2, 3]
    return a, b, c, d

print(f())
