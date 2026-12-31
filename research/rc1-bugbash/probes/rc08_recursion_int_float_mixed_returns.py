def g(n):
    if n == 0:
        return 0
    if n == 1:
        return 0.5
    return g(n - 1) + g(n - 2)

print(g(0), g(1), g(5))
