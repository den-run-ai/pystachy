def f(a, b, c):
    return [a, b, c]

it = iter([1, 2, 3, 4])
next(it)
print(f(*it))
