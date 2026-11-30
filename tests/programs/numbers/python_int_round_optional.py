# pystachy: python-int
# round(x, n) of ints where n may be None, in a module that opts in (docs/python-int.md): x itself for
# None, as round(x) gives it, past 64 bits too (#1777), through int | None, Optional[int] and
# bool | None ndigits and through None itself.
from typing import Optional


def pep604(x: int, n: int | None):
    return round(x, n)


def optional(x: int, n: Optional[int]):
    return round(x, n)


def flag(x: int, n: bool | None):
    return round(x, n)


for x in [12345, -12345, 2 ** 63 - 1, -2 ** 63, 10 ** 30 + 51, -(10 ** 30) - 51]:
    print(x, [pep604(x, n) for n in [None, -2, -1, 0, 2]], [optional(x, n) for n in [None, -3, 1]])
    print(flag(x, None), flag(x, True), flag(x, False), round(x, None), round(x, None) + 1)
