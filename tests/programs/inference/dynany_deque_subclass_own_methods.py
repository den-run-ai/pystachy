# pystachy: dynamic-any
# A deque subclass that defines some comparison methods, compared through Any with deques of other
# items (#1950): its own methods answer, first where it is on the right of a deque, and those it
# takes from deque compare items, the inherited != too beside its own ==; None and a list decline
from collections import deque
from typing import Any


class F(deque[int]):
    def __gt__(self, other: Any) -> bool:
        print("F.gt")
        return True


class G(deque[int]):
    def __eq__(self, other: object) -> bool:
        print("G.eq")
        return True


class H(deque[int]):
    def __ne__(self, other: object) -> bool:
        print("H.ne")
        return False


def show(name: str, x: Any, y: Any) -> None:
    out: list[str] = []
    for op in ["<", ">", "==", "!="]:
        try:
            if op == "<":
                r = x < y
            elif op == ">":
                r = x > y
            elif op == "==":
                r = x == y
            else:
                r = x != y
            out.append(f"{op} {r}")
        except TypeError as e:
            out.append(f"{op} TypeError({e})")
    print(name, "; ".join(out))


def main() -> None:
    d: Any = deque(["a"])
    e: Any = deque([1.0])
    f: Any = F([1])
    g: Any = G([1])
    h: Any = H([1])
    show("d f", d, f)
    show("f d", f, d)
    show("e f", e, f)
    show("f e", f, e)
    show("d g", d, g)
    show("g d", g, d)
    show("e h", e, h)
    show("h e", h, e)
    show("f 1", f, 1)
    show("g None", g, None)
    show("h list", h, [1])


main()
