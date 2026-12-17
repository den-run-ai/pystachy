# pystachy: dynamic-any
from typing import Any


def token(x: Any) -> int:
    return id(x)


def test(n: int) -> None:
    a = n + 1000
    b = a
    saved = token(a)
    a = 0
    reused = False
    i = 0
    while i < 20000:
        t = [n + 1000, n + 2000, str(i)]
        if token(t[0]) == saved or token(t[1]) == saved:
            reused = True
            break
        i += 1
    print(reused, b > 0, a)


test(1)
