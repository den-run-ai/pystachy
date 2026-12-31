def f(a, b, c, d):
    return [a, b, c, d]

xs = [2, 3]
print(f(1, *xs, 4), f(*xs, *xs), f(*[1], 2, *(3, 4)))
