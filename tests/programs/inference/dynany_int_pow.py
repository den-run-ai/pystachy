# pystachy: dynamic-any
# int(x, base) and pow(a, b, m) of Any values, as CPython's: int()'s base is checked (its __index__,
# then its range) before x must be a str; pow()'s three ints give their modular power, a float
# among them float_pow's TypeError, other types the unsupported-operand TypeError
from typing import Any


class I:
    def __index__(self) -> int:
        print("index")
        return 16


def attempt(what: str, f: Any) -> None:
    try:
        print(what, f())
    except TypeError as e:
        print(what, "TypeError:", e)
    except ValueError as e:
        print(what, "ValueError:", e)


s: Any = "ff"
n: Any = 255
b: Any = I()
t: Any = True
print(int(s, 16), int(s, b), int(s, base=16), int("0x1f", 0), int(s, t + 15))
attempt("int of int", lambda: int(n, 16))
attempt("base range", lambda: int(n, 99))
attempt("base str", lambda: int(s, s))
attempt("bad digits", lambda: int(s, 10))
x: Any = 3
e: Any = 4
m: Any = 5
f: Any = 2.0
print(pow(x, e, m), pow(x, 4, m), pow(3, e, 5), pow(x, -1, 7), pow(t, e, m), pow(x, e, -7))
attempt("float base", lambda: pow(f, e, m))
attempt("float mod", lambda: pow(x, e, 5.0))
attempt("str", lambda: pow(s, e, m))
attempt("zero mod", lambda: pow(x, e, 0))
attempt("not invertible", lambda: pow(2, -1, e))
attempt("list", lambda: pow(x, [1], m))
