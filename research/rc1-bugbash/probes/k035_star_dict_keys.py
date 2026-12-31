def f(a, b):
    return a + b

d = {"x": 1, "y": 2}
print(f(*d))
print(f(*d.values()))
