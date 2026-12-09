# pystachy: python-int
# float | None and bool | None ordered and compared with promoting ints past 64 bits, in both
# operand orders: by value as CPython compares them, NaN and infinities included, and None
# ordered against an int raising CPython's TypeError
def fcmp(f: float | None, n: int) -> str:
    out = str(f == n) + " " + str(n == f) + " " + str(f != n)
    try:
        out += " " + str(f < n) + " " + str(n <= f) + " " + str(f > n) + " " + str(n >= f)
    except TypeError as e:
        out += " TypeError: " + str(e)
    return out


def bcmp(b: bool | None, n: int) -> str:
    out = str(b == n) + " " + str(n != b)
    try:
        out += " " + str(b < n) + " " + str(n > b)
    except TypeError as e:
        out += " TypeError: " + str(e)
    return out


def main() -> None:
    big = 2 ** 70
    floats: list[float | None] = [2.5, None, float(2 ** 70), float("nan"), float("inf"), -1e30]
    for f in floats:
        print(f, [fcmp(f, n) for n in [big, big + 1, -big]])
    bools: list[bool | None] = [True, None]
    for b in bools:
        print(b, [bcmp(b, n) for n in [big, big // 2 ** 70, -big]])


main()
