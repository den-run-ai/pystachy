# pystachy: dynamic-any
# deque comparisons through Any as CPython's deque_richcompare makes them (#1954, #1961), for deques
# of one item type and of two: the first pair of items that differ by == decides, compared again
# by the operator itself (!= by the items' __ne__), and an item's __eq__ that mutates either deque
# raises RuntimeError at the next read
from collections import deque
from typing import Any

log: list[str] = []
target: list[Any] = []


class P:
    def __init__(self, v: int, grow: bool = False) -> None:
        self.v = v
        self.grow = grow

    def __eq__(self, other: Any) -> bool:
        log.append(f"P{self.v}")
        if self.grow and len(target) > 0:
            target[0].append(target[0][0])
        return self.v == other.v

    def __ne__(self, other: Any) -> bool:
        log.append(f"Pne{self.v}")
        return self.v != other.v

    def __lt__(self, other: Any) -> bool:
        log.append(f"Plt{self.v}")
        return self.v < other.v

    def __le__(self, other: Any) -> bool:
        log.append(f"Ple{self.v}")
        return self.v <= other.v


class Q:
    def __init__(self, v: int) -> None:
        self.v = v

    def __eq__(self, other: Any) -> bool:
        log.append(f"Q{self.v}")
        return self.v == other.v

    def __lt__(self, other: Any) -> bool:
        log.append(f"Qlt{self.v}")
        return self.v < other.v

    def __ge__(self, other: Any) -> bool:
        log.append(f"Qge{self.v}")
        return self.v >= other.v


def show(name: str, f: Any) -> None:
    try:
        r = f()
        print(name, r, log)
    except RuntimeError as e:
        print(name, "RuntimeError", e, log)
    log.clear()


def main() -> None:
    a: Any = deque([P(1), P(2)])
    b: Any = deque([P(1), P(3)])
    c: Any = deque([Q(1), Q(3)])
    d: Any = deque([Q(1)])
    show("same ==", lambda: a == b)
    show("same !=", lambda: a != b)
    show("same <", lambda: a < b)
    show("same <=", lambda: a <= b)
    show("same >=", lambda: b >= a)
    show("cross ==", lambda: a == c)
    show("cross !=", lambda: a != c)
    show("cross <", lambda: a < c)
    show("cross <=", lambda: a <= c)
    show("cross >", lambda: c > a)
    show("cross >=", lambda: c >= a)
    show("cross == length", lambda: a == d)
    show("cross != length", lambda: a != d)
    show("cross > prefix", lambda: a > d)
    show("cross == right first", lambda: c == a)
    show("cross != right first", lambda: c != a)  # (Q has no __ne__: its __eq__ again)
    for kind in ["same", "cross"]:
        g: Any = deque([P(1, True)])
        h: Any = deque([P(2)]) if kind == "same" else deque([Q(2)])
        target.clear()
        target.append(h)
        show(f"{kind} < differ", lambda: g < h)
        print(len(h))
    for op in ["==", "!=", "<", ">"]:
        for who in ["left", "right"]:
            x: Any = deque([P(1, True)])
            y: Any = deque([P(1)]) if op != "<" else deque([P(1), P(2)])
            z: Any = deque([Q(1)]) if op != "<" else deque([Q(1), Q(2)])
            target.clear()
            target.append(x if who == "left" else y)
            show(f"same {op} {who}", lambda: x == y if op == "==" else x != y if op == "!=" else x < y if op == "<" else x > y)
            x2: Any = deque([P(1, True)])
            target[0] = x2 if who == "left" else z
            show(f"cross {op} {who}", lambda: x2 == z if op == "==" else x2 != z if op == "!=" else x2 < z if op == "<" else x2 > z)


main()
