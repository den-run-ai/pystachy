def f(a, b, c, d, e):
    return (a, b, c, d, e)

print(f(0, *map(int, "12"), *zip("a", "b"), 9))
print(f(*(1, 2), *range(3)))
