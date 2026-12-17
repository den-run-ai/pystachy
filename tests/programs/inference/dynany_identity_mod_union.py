# pystachy: dynamic-any
# x % m, divmod(x, m) and x %= m where x is an int narrowed from a closed union: the
# remainder is x itself where CPython's is, as for a plain int, and the narrowed payload
# stays behind its tag test (the shape of datetime's _accum()).
from typing import Any


def show(label: str, a: Any, b: Any) -> None:
    print(" ", label, a is b, a == b)


def rem(num: int | float, m: int) -> None:
    if isinstance(num, float):
        print("  float", num % m)
        return
    show("rem", num % m, num)


def pair(num: int | float, m: int) -> tuple[int, int]:
    if isinstance(num, float):
        return 0, 0
    days, rest = divmod(num, m)
    return days, rest


def aug(num: int | str, m: int) -> None:
    if isinstance(num, str):
        return
    b: Any = num
    num %= m
    show("aug", num, b)


def accum(d: int, num: int | float, per_day: int) -> tuple[int, int]:
    if isinstance(num, float):
        return accum(d, int(num), per_day)
    if per_day == 0:
        return d + num * 7, 0
    days, rest = divmod(num, per_day)
    return d + days, rest


big = int("10000000000")
for x, m in [(big, 1 << 50), (-big, 1 << 50), (big, 7), (1000, 2000)]:
    print(x, m)
    rem(x, m)
    print(" ", pair(x, m))
    aug(x, m)
rem(2.5, 1 << 40)
print(accum(1, big, 1 << 50), accum(1, 2.5, 0), accum(1, 3.0, 2))
