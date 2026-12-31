def f(a, b, /, c, *, d=4):
    return (a, b, c, d)

print(f(1, 2, 3), f(1, 2, c=5), f(1, 2, 3, d=0))
try:
    f(1, b=2, c=3)
except TypeError as e:
    print("TypeError")
