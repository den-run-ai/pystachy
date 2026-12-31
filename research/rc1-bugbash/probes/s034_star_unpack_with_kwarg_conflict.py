def f(a, b):
    return a - b

try:
    print(f(*[1], b=5))
    print(f(*[1, 2], b=5))
except TypeError as e:
    print("TypeError", e)
