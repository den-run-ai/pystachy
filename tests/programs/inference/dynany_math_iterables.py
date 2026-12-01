# pystachy: dynamic-any
# math.fsum(), math.prod(), math.dist() and math.isclose() of Any values, as CPython's take them:
# fsum's and prod's items as they come (a generator's next item only after the last one was made a
# float or multiplied), fsum's, dist's and isclose's as PyFloat_AsDouble() makes them (__float__,
# else __index__, no str parsed), prod's by PyNumber_Multiply from start (1)
import math
from typing import Any


class F:
    def __init__(self, v: float) -> None:
        self.v = v

    def __float__(self) -> float:
        print("float", self.v)
        return self.v


class I:
    def __init__(self, v: int) -> None:
        self.v = v

    def __index__(self) -> int:
        print("index", self.v)
        return self.v


class M:
    def __init__(self, v: int) -> None:
        self.v = v

    def __mul__(self, other: Any) -> Any:
        print("mul", self.v, other)
        return M(self.v * 10)

    def __rmul__(self, other: Any) -> Any:
        print("rmul", self.v, other)
        return self.v * other

    def __repr__(self) -> str:
        return f"M({self.v})"


def gen(xs: list[Any]) -> Any:
    for x in xs:
        print("yield", x if not isinstance(x, F) and not isinstance(x, I) else "obj")
        yield x


def attempt(what: str, f: Any) -> None:
    try:
        print(what, f())
    except TypeError as e:
        print(what, "TypeError:", e)
    except ValueError as e:
        print(what, "ValueError:", e)
    except OverflowError as e:
        print(what, "OverflowError:", e)


xs: Any = [0.1, 0.2, 0.3]
items: list[Any] = [1, 2.5, True, F(0.25), I(3)]
print(math.fsum(xs), math.fsum(items), math.fsum(tuple(items)), math.fsum(gen([])))
attempt("fsum gen", lambda: math.fsum(gen([1, F(2.0), I(3), 4])))
attempt("fsum genexp", lambda: math.fsum(x * 2 for x in xs))
attempt("fsum str", lambda: math.fsum(gen([1, "2", 3])))
attempt("fsum none", lambda: math.fsum(gen([1, None])))
attempt("fsum inf", lambda: math.fsum([1e308, 1e308, -1e308]))
ns: Any = [2, 3, 4]
print(math.prod(ns), math.prod(ns, start=2), math.prod([2, 0.5, True]), math.prod(gen([])))
attempt("prod gen", lambda: math.prod(gen([2, 3, 4])))
attempt("prod seq", lambda: math.prod(["ab", 3]))
attempt("prod objects", lambda: math.prod([2, M(3)]))
attempt("prod objects first", lambda: math.prod([M(3), 2], start=M(1)))
attempt("prod bad", lambda: math.prod(gen([2, None, 3])))
s: Any = 1.5
print(math.prod([2, 3], start=s), math.prod((x for x in ns), start=s))
p: Any = (0, 0)
q: Any = [3.0, I(4)]
print(math.dist(p, q), math.dist([F(1.0), 1], (4, 5)))
one: list[Any] = [F(1.0)]
attempt("dist dim", lambda: math.dist(one, [1, 2]))
attempt("dist str", lambda: math.dist([1, "a"], [F(1.0), 2]))
a: Any = 1.0
b: Any = I(1)
c: Any = F(2.0)
n: Any = None
print(math.isclose(a, 1.0 + 1e-12), math.isclose(c, b), math.isclose(a, a, rel_tol=0.5, abs_tol=b))
t: Any = "1"
attempt("isclose str", lambda: math.isclose(a, t))
attempt("isclose none", lambda: math.isclose(n, c))
fs: Any = math.fsum
print(fs([1.5, 2]), fs(x for x in items))
