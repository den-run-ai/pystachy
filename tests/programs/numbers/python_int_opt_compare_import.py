# an ordinary module's int | None and float | None compared with a promoting int past 64 bits from a
# module that opts in (tests/python_int_modules/promoting_module.py): by value, as CPython compares
from promoting_module import factorial


def main() -> None:
    big = factorial(25)
    i: int | None = 5
    f: float | None = 2.5
    n: int | None = None
    print(i == big, big == i, i != big, i < big, big > i)
    print(f == big, big != f, f < big, big <= f)
    print(n == big, big != n)
    g: float | None = float(big)
    print(g == big, big == g, g >= big)


main()
