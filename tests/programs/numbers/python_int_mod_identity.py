# pystachy: dynamic-any
# pystachy: python-int
# x % m of promoting ints, past 64 bits too, gives x itself where CPython's remainder does: from
# locals, parameters, fields, x %= m and a typed function's result.
from typing import Any


class Box:
    def __init__(self, v: int) -> None:
        self.v = v


def show(label: str, a: Any, b: Any) -> None:
    print(" ", label, a is b, a == b)


def rem(x: int, m: int) -> int:
    return x % m


def param(x: int, m: int) -> None:
    show("param", x % m, x)


def aug_field(box: Box, m: int) -> None:
    b: Any = box.v
    box.v %= m
    show("aug field", box.v, b)


cases = [
    ("1180591620717411303424", "1208925819614629174706176"),  # 2**70 below 2**80: x
    ("36893488147419103232", "1180591620717411303424"),  # 2**65, 2**70: three digits each, x
    ("1180591620717411303425", "1180591620717411303429"),  # equal top digits
    ("-1180591620717411303424", "-1208925819614629174706176"),  # both negative: x
    ("-1180591620717411303424", "1208925819614629174706176"),  # signs differ
    ("2305843009213693952", "9223372036854775808"),  # 2**61 below 2**63: x
    ("10000000000", "18446744073709551616"),  # 64-bit x below 2**64: x
    ("18446744073709551616", "10000000000"),
    ("-9223372036854775808", "-18446744073709551616"),  # -2**63 below -2**64: x
]
for xs, ms in cases:
    x = int(xs)
    m = int(ms)
    print(xs, "%", ms, "=", x % m)
    a: Any = x % m
    b: Any = x
    show("local", a, b)
    param(x, m)
    r: Any = rem(x, m)
    show("result", r, b)
    box = Box(x)
    show("field", box.v % m, box.v)
    y = x
    y %= m
    show("aug local", y, b)
    aug_field(Box(x), m)
    p: Any = x
    q: Any = m
    show("any", p % q, p)
    show("divmod any", divmod(p, q)[1], p)
