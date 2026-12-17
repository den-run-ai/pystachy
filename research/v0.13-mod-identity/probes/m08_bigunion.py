# pystachy: dynamic-any
# pystachy: python-int
from typing import Any


def check(x: int | str, m: int) -> None:
    if isinstance(x, str):
        return
    original: Any = x
    r: Any = x % m
    print(r is original, r == original)


check(int("1180591620717411303424"), int("1208925819614629174706176"))
check(int("1180591620717411303425"), int("1180591620717411303429"))
check(int("1000"), int("1208925819614629174706176"))
