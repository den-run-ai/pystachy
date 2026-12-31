def f(a, b=2, c=3):
    return (a, b, c)

for xs in ([1], [1, 9], [1, 9, 8]):
    print(f(*xs))
try:
    f(*[1, 2, 3, 4])
except TypeError as e:
    print("TypeError", e)
