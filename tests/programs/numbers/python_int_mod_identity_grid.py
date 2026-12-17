# pystachy: dynamic-any
# pystachy: python-int
# x % m and x %= m are x itself (1) or a new object (0) for promoting typed and Any ints past 64
# bits (and divmod()'s remainder of Any ints), as CPython's remainder keeps its left operand.
from typing import Any

texts = ["0", "1", "-1", "5", "1000", "1073741823", "1073741824", "2147483648", "-2147483648", "1152921504606846975",
         "1152921504606846976", "4611686018427387904", "9223372036854775807", "-9223372036854775808", "9223372036854775808",
         "-9223372036854775809", "18446744073709551616", "-18446744073709551616", "36893488147419103232", "1180591620717411303424",
         "1180591620717411303425", "-1180591620717411303424", "1237940039285380274899124224", "1237940039285380274899124225",
         "1298074214633706907132624082305024", "-1298074214633706907132624082305024", "10000000000"]
xs: list[int] = [int(t) for t in texts]
anys: list[Any] = [int(t) for t in texts]


def typed() -> str:
    out = ""
    for x in xs:
        for m in xs:
            if m == 0:
                out += "-"
                continue
            a: Any = x % m
            b: Any = x
            out += "1" if a is b else "0"
        out += "\n"
    return out


def aug() -> str:
    out = ""
    for x in xs:
        for m in xs:
            if m == 0:
                out += "-"
                continue
            b: Any = x
            y = x
            y %= m
            a: Any = y
            out += "1" if a is b else "0"
        out += "\n"
    return out


def dynamic() -> str:
    out = ""
    for x in anys:
        for m in anys:
            if m == 0:
                out += "-"
                continue
            a = x % m
            d = divmod(x, m)
            out += ("1" if a is x else "0") + ("1" if d[1] is x else "0")
        out += "\n"
    return out


print(typed())
print(aug())
print(dynamic())
