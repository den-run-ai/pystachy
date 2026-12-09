# pystachy: dynamic-any
# A deque subclass's object compared through Any with a deque of other items (#1950): ==, != and
# orderings compare items as CPython's deque does, in both operand orders, for a subclass, its
# subclass, a sibling and an unparameterized subclass
from collections import deque
from typing import Any


class D(deque[int]):
    pass


class E(deque[int]):
    pass


class D2(D):
    def total(self) -> int:
        return sum(self)


class T(deque):
    pass


def order(x: Any, y: Any) -> None:
    out: list[str] = []
    for name in ["<", "<=", ">", ">=", "==", "!="]:
        try:
            if name == "<":
                r = x < y
            elif name == "<=":
                r = x <= y
            elif name == ">":
                r = x > y
            elif name == ">=":
                r = x >= y
            elif name == "==":
                r = x == y
            else:
                r = x != y
            out.append(f"{name} {r}")
        except TypeError as e:
            out.append(f"{name} TypeError({e})")
    print("; ".join(out))


def main() -> None:
    a: Any = D([1, 2])
    b: Any = E([1, 2, 3])
    c: Any = D2([1, 2])
    d: Any = deque(["a"])
    e: Any = deque([1.0, 2.0])
    f: Any = T([1, 2])
    none: deque[int] = deque(maxlen=3)
    g: Any = none
    h: Any = [1, 2]
    order(a, d)
    order(d, a)
    order(c, d)
    order(d, c)
    order(a, e)
    order(e, a)
    order(e, b)
    order(a, b)
    order(b, a)
    order(c, b)
    order(f, a)
    order(a, f)
    order(g, a)
    order(a, h)
    order(h, c)
    print(c.total(), len(f))


main()
