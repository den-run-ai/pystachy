def f():
    if (k := 2) > 1:
        g = [k * i for i in range(3)]
        h = (k * i for i in range(3))
        k = 7
        return g, list(h)
    return [], []

print(f())
