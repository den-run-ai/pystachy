# pystachy: dynamic-any
# x % m and x %= m of typed ints give x itself where CPython's remainder does: |x| has fewer
# 30-bit digits than |m|, or as many and a smaller top digit, x has m's sign, and the operands
# are not both one digit long. Other remainders are new objects.
from typing import Any


class Box:
    def __init__(self, v: int) -> None:
        self.v = v


def show(label: str, a: Any, b: Any) -> None:
    print(" ", label, a is b, a == b)


def param(x: int, m: int) -> None:
    show("param", x % m, x)


def aug_local(x: int, m: int) -> None:
    b: Any = x
    x %= m
    show("aug local", x, b)


def aug_field(box: Box, m: int) -> None:
    b: Any = box.v
    box.v %= m
    show("aug field", box.v, b)


cases = [
    ("10000000000", "1125899906842624"),  # three digits below four: x
    ("-10000000000", "-1125899906842624"),  # both negative: x
    ("-10000000000", "1125899906842624"),  # signs differ: m is added
    ("10000000000", "-1125899906842624"),
    ("1000", "2000"),  # both one digit: a new object
    ("2147483648", "2147483653"),  # equal top digits
    ("2147483648", "4294967296"),  # smaller top digit: x
    ("10000000000", "10000000001"),
    ("1500", "1099511627776"),  # one digit below two: x
    ("2305843009213693952", "4611686018427387904"),  # three digits each, top 2 below 4: x
    ("-9223372036854775808", "-9223372036854775807"),
    ("9223372036854775807", "-9223372036854775808"),
]
for xs, ms in cases:
    x = int(xs)
    m = int(ms)
    print(xs, "%", ms, "=", x % m)
    a: Any = x % m
    b: Any = x
    show("local", a, b)
    c: Any = x % m
    show("two reads", a, c)
    param(x, m)
    box = Box(x)
    show("field", box.v % m, box.v)
    f: Any = box.v % m
    g: Any = box.v % m
    show("field reads", f, g)
    aug_local(x, m)
    aug_field(Box(x), m)

big = 1 << 50
lit: Any = 10000000000 % big
same: Any = 10000000000
print("literal", lit is same)
flag = True
r: Any = flag % big
print("bool", type(r).__name__, r, r is True)
small = int("10000000000")
s: Any = small % 7
t: Any = small
print("short modulus", s is t, s)
