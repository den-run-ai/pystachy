# pystachy: dynamic-any
# x % m, divmod(x, m) and x %= m of Any ints give x itself where CPython's remainder does; a bool
# gives a new int, and a float modulus a float.
from typing import Any

x: Any = int("10000000000")
moduli: list[Any] = [1 << 50, -(1 << 50), 10000000001, 1 << 31, 7, True]
for m in moduli:
    r = x % m
    q, d = divmod(x, m)
    y = x
    y %= m
    print(m, r is x, d is x, y is x, q, d)
n: Any = -x
print(n % -(1 << 50) is n, divmod(n, -(1 << 50))[1] is n, n % (1 << 50) is n)
flag: Any = True
b = flag % (1 << 40)
print(type(b).__name__, b, b is flag)
z: Any = 0
print(z % (1 << 40) is z, (x % 2.5), type(x % 2.5).__name__)
e: Any = 1500
print(e % (1 << 40) is e, e % 2000 is e)
