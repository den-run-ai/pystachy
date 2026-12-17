import tomllib

def fact(n: int) -> int:
    r = 1
    for i in range(2, n + 1):
        r *= i
    return r
print(fact(20), 2 ** 62, -(2 ** 63), (2 ** 62) * 2 - 1 + (2 ** 62) * 2)
try:
    print(fact(25))
except OverflowError as e:
    print("OverflowError")
