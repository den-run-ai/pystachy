# pystachy: dynamic-any
from typing import Any


def same(a: Any, b: Any) -> bool:
    return a is b


vals: list[Any] = [int("5"), int("1000"), int("-1000"), int("1073741824"), int("-3000000000"),
                   int("4611686018427387904"), True, False, float("2.5"), float("-1e300")]
for x in vals:
    out = []
    for m in [int("3"), int("2000000000"), int("-2000000000"), int("9000000000000000000"), True, float("7.5")]:
        try:
            r = x % m
            d = divmod(x, m)
            out.append(("K" if same(r, x) else "n") + ("K" if same(d[1], x) else "n") + type(r).__name__[0])
        except ZeroDivisionError:
            out.append("Z")
    print(repr(x), " ".join(out))
