# min() and max() of an int and a float return the argument that wins, compared exactly:
# an int | float that prints as the int or the float it is
def arg(x):
    print("arg", x)
    return x


def larger(a, b):
    return max(a, b)


def clamp(x, lo, hi):
    return max(lo, min(x, hi))


print(max(1, 2.5), max(3, 2.5), min(3, 0.5), min(0.5, 3))
print(max(3, 3.0), max(3.0, 3), min(3, 3.0), min(3.0, 3))
print(max(9007199254740993, 2.0**53), min(9007199254740993, 2.0**53))
print(max(-0.0, 0), max(0, -0.0))
nan = float("nan")
print(max(1, nan), max(nan, 1), min(1, nan), min(nan, 1))
print(max(arg(1), arg(2.5), arg(2)))
x = max(1, 2.5, 7)
print(x, type(x).__name__, x + 0.5, x > 6.5)
print(larger(1, 2.5), larger(3, 2.5), larger(1, 2))
print(clamp(5, 0, 2.5), clamp(1.5, 0, 10), clamp(-1, 0, 2.5))
u = larger(1, 2.5)
print(max(3, u), min(2, u), max(u, 3), min(4, u, 0.5), max(0, u, 7))
print(f"{max(1, 2.5)} {min(4, 1.5)!r}", str(max(4, 1.5)), [max(3, 2.5), min(1, 0.5)])
z: float = max(3, 2.5)
print(z)
best = 5
for v in [1.5, 2.5, 7.5]:
    best = max(best, v)
    print(best)
