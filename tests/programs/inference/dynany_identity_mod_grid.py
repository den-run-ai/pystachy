# pystachy: dynamic-any
# x % m is x itself (1) or a new object (0) for 64-bit typed and Any ints (and divmod()'s remainder
# of Any ints): each pair of operands of the table, as CPython's remainder keeps its left operand.
from typing import Any

texts = ["0", "1", "-1", "5", "-5", "256", "257", "-6", "1000", "-1000", "1073741823", "1073741824", "-1073741824",
         "1073741825", "2147483648", "-2147483648", "2147483653", "1099511627776", "-1099511627776", "576460752303423487",
         "576460752303423488", "1152921504606846975", "1152921504606846976", "-1152921504606846976", "1152921504606846977",
         "2305843009213693952", "4611686018427387904", "9223372036854775807", "-9223372036854775807", "-9223372036854775808",
         "10000000000", "-10000000000", "10000000001"]
xs: list[int] = [int(t) for t in texts]
anys: list[Any] = [int(t) for t in texts]


def typed() -> str:
    out = ""
    for x in xs:
        for m in xs:
            if m == 0 or (x == -9223372036854775808 and m == -1):
                out += "-"
                continue
            a: Any = x % m
            b: Any = x
            out += "1" if a is b else "0"
        out += "\n"
    return out


def dynamic() -> str:
    out = ""
    for x in anys:
        for m in anys:
            if m == 0 or (x == -9223372036854775808 and m == -1):
                out += "-"
                continue
            a = x % m
            d = divmod(x, m)
            out += ("1" if a is x else "0") + ("1" if d[1] is x else "0")
        out += "\n"
    return out


print(typed())
print(dynamic())
