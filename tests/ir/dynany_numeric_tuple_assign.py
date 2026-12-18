# pystachy: dynamic-any
# A closed numeric function may swap its locals by tuple assignment without boxing:
# each target takes its item's object, so no copy makes two bindings share one.
# A returned name still keeps the object its item had (fib's a, swap's b).
from typing import Any


def fib(n: int) -> int:
    a, b = 0, 1
    for _ in range(n):
        a, b = b, (a + b) % 1000003
    return a


def gcd(a: int, b: int) -> int:
    while b != 0:
        a, b = b, a % b
    return a


def swap(x: float, y: float) -> float:
    a, b = x, y
    a, b = b, a
    return b


def same(x: Any, y: Any) -> bool:
    return x is y


print(fib(30), gcd(84, 36), swap(1.5, 2.5), same(1, 1))
