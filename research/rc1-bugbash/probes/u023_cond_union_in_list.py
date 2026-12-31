def g(i):
    return i if i % 2 else str(i)

vals = [g(i) for i in range(4)]
print(vals, [type(v).__name__ for v in vals])
