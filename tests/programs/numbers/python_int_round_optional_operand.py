# pystachy: python-int
# round(x, n) of an int | None x in a module that opts in (docs/python-int.md), where n may be None
# too: x itself for None, else the nearest multiple of 10**-n, ties to the even one, past 64 bits
# too (#1777); for a None x, CPython's TypeError.
def both(x: int | None, n: int | None):
    return round(x, n)


def operand(x: int | None, n: int):
    return round(x, n)


for x in [12345, -12345, 2 ** 63 - 1, 10 ** 30 + 51, -(10 ** 30) - 51]:
    print(x, [both(x, n) for n in [None, -2, -1, 0]], [operand(x, n) for n in [-2, -1, 0]])
try:
    print(both(None, -1))
except TypeError as e:
    print(e)
try:
    print(operand(None, -1))
except TypeError as e:
    print(e)
