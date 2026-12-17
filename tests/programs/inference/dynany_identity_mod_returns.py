# pystachy: dynamic-any
# A typed function returning x % m may return its argument x itself, as CPython's remainder does:
# its callers keep x's object for it (expressions.mod_identity, analysis.numeric_aliases).
from typing import Any


def rem(x: int, m: int) -> int:
    return x % m


def rem_alias(x: int, m: int) -> int:
    r = x % m
    return r


def rem_aug(x: int, m: int) -> int:
    x %= m
    return x


def rem_short(x: int) -> int:
    return x % 1000


def rem_left(m: int) -> int:
    return 10000000000 % m


for ms in ["1125899906842624", "10000000001", "-1125899906842624"]:
    x = int("10000000000")
    m = int(ms)
    b: Any = x
    print(ms)
    y: Any = rem(x, m)
    print("  rem", y is b, y == b)
    y = rem_alias(x, m)
    print("  alias", y is b, y == b)
    y = rem_aug(x, m)
    print("  aug", y is b, y == b)
    y = rem_short(x)
    print("  short", y is b, y == b)
    k: Any = rem_left(m)
    print("  left", k == 10000000000)
