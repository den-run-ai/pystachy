# pystachy: dynamic-any
# pow(a, b, None) where an argument is an Any value is pow(a, b), as CPython's: PyNumber_Power takes
# a None modulus as none, whether it is written, held in an Any value or in a typed optional; a
# class's __pow__ is then called with two arguments, and a failure names two types, not three
from typing import Any


class P:
    def __init__(self, v: int) -> None:
        self.v = v

    def __pow__(self, other: int) -> int:
        return self.v ** other


def modulus(v: int) -> int | None:
    return None if v == 0 else v


def attempt(what: str, f: Any) -> None:
    try:
        print(what, f())
    except TypeError as e:
        print(what, "TypeError:", e)


x: Any = 2
f: Any = 2.5
y: Any = 3
neg: Any = -1
n: Any = None
m: Any = 7
t: Any = True
print(pow(x, 3, None), pow(f, 2, None), pow(3, y, None), pow(2.0, y, None), pow(x, neg, None), pow(t, y, None))
print(pow(x, 3, n), pow(f, 2, n), pow(3, y, n), pow(x, y, n), pow(5, 2, n), pow(x, neg, n), pow(x, t, n))
print(pow(x, y, m), pow(x, neg, m), pow(5, y, m))
print(pow(x, y, modulus(7)), pow(x, y, modulus(0)), pow(3, y, modulus(5)), pow(f, 2, modulus(0)))
o: Any = P(3)
print(pow(o, 2, None), pow(o, 2, n))
r: Any = pow(x, y, n)
print(type(r).__name__, type(pow(x, neg, n)).__name__, type(pow(f, y, n)).__name__, type(pow(x, y, m)).__name__)
attempt("str base", lambda: pow("s", y, None))
attempt("str base, Any None", lambda: pow("s", y, n))
attempt("str mod", lambda: pow(x, y, "s"))
attempt("float with mod", lambda: pow(f, y, m))
attempt("optional float", lambda: pow(f, y, modulus(5)))
