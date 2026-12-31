def f(n):
    if n > 0:
        return f(n - 1) * 2
    return 1.5

print(f(0), f(3))
