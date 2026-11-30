# pystachy: python-int
# round() of a float that a union or an optional holds, in a module that opts in (docs/python-int.md):
# the nearest int, ties to even, past 64 bits too (#1777), as of a float; for None, CPython's TypeError.
# With ndigits, a closed union's int and float members give its 64-bit int and its float.
def number(u: int | float):
    return round(u)


def maybe(x: float | None):
    return round(x)


def flag(u: bool | float):
    return round(u)


def places(u: int | float, n: int):
    return round(u, n)


for u in [2.5, -3.5, 7, 1e20, -1.5e19]:
    print(number(u), number(u) + 1, places(u, 0), places(u, -1))
for b in [True, 0.5, 1e20]:
    print(flag(b), flag(b) - 1)
for x in [0.5, 1e20, -9.3e18]:
    print(maybe(x), maybe(x) + 1)
print(places(12345, -2), places(-12345.0, -2), places(25, -1), places(2.675, 2))
try:
    print(maybe(None))
except TypeError as e:
    print(e)
