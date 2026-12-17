# pystachy: dynamic-any
from typing import Any


def same(a: Any, b: Any) -> bool:
    return a is b


def keep(x: int, m: int) -> str:
    r = x % m
    y = x
    y %= m
    try:
        q = divmod(x, m)
    except OverflowError:
        q = (0, 0)
    return ("K" if same(r, x) else "n") + ("K" if same(y, x) else "n") + ("K" if same(q[1], x) else "n") if q != (0, 0) or m != -1 else "-"


vals = ["0", "1", "-1", "7", "-7", "1000", "-1000", "1073741823", "1073741824", "-1073741824",
        "1073741825", "2147483648", "1152921504606846975", "1152921504606846976",
        "-1152921504606846976", "1152921504606846977", "4611686018427387904",
        "9223372036854775807", "-9223372036854775807", "-9223372036854775808"]
for sx in vals:
    row = []
    for sm in vals:
        x = int(sx)
        m = int(sm)
        if m == 0:
            continue
        row.append(keep(x, m))
    print(sx, " ".join(row))
