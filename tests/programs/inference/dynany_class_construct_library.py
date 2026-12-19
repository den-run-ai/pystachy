# pystachy: dynamic-any
# A library class with methods, called through an Any alias, is constructed as CPython does
# (statistics' _exact_ratio test calls Decimal so); its initializer is compiled nowhere else.
from decimal import Decimal
from typing import Any


def argument(text: str) -> str:
    print("argument", text)
    return text


D: Any = Decimal
x = D(argument("0.125"))
print(x, type(x).__name__, x.as_integer_ratio())
y = D(3)
print(y, x + y, x < y, x == D("0.1250"))
try:
    D(argument("nan?"))
except Exception as exc:
    print(type(exc).__name__)
