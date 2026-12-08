# pystachy: dynamic-any
# A deque subclass's own comparison method, which CPython asks first, returning NotImplemented:
# the deque's own comparison then compares items, and the method runs once, with the subclass's
# object on either side; one that answers is the answer (#1950)
from collections import deque
from typing import Any


class D(deque[int]):
    def __eq__(self, o: object) -> bool:
        print("D.__eq__")
        return NotImplemented

    def __ne__(self, o: object) -> bool:
        print("D.__ne__")
        return NotImplemented

    def __gt__(self, o: object) -> bool:
        print("D.__gt__")
        return NotImplemented


class E(deque[int]):
    def __le__(self, o: object) -> bool:
        print("E.__le__")
        return True


class F(deque[int]):
    def __eq__(self, o: object) -> bool:
        print("F.__eq__")
        return False


class G(deque[str]):
    def __eq__(self, o: object) -> bool:
        print("G.__eq__")
        return True


a: Any = deque([1.0])
two: Any = deque([2])
d: Any = D([1])
e: Any = E([1])
f: Any = F([1])
s: Any = deque(["x"])
g: Any = G(["x"])
n: Any = 3
print(a == d, a != d, a < d, a > d, a <= d)
print(d == a, d != a, d < a, d > a)
print(two == d, two != d, two < d, two > d)
print(a >= e, a < e, e <= a)
print(a == f, a != f, f == a)
print(g == s, s == g, g != s, s != g, a == g)
print(d == n, d != n)
try:
    print(n < d)
except TypeError as x:
    print("TypeError", x)
