# pystachy: dynamic-any
from typing import Any


def check(x: int, m: int) -> None:
    original: Any = x
    n = (saved := x % m) + 1
    result: Any = saved
    print(n, result is original)


def echo(x: int) -> int:
    return x


def nested(x: int, m: int) -> int:
    return (echo(x) % m) % m


check(int("1000"), 1 << 40)
x = int("1000")
a: Any = x
b: Any = nested(x, 1 << 40)
print(a is b)
