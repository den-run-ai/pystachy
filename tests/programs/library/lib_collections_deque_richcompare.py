# deque comparisons as CPython's deque_richcompare makes them (#1954, #1961): the first pair of
# items that differ by == (identity first) decides, compared again by the operator itself (!= by
# the items' __ne__), lengths decide where none differ, and both deques are read through their
# iterators, so that an item's __eq__ that mutates either deque raises at the next read
from collections import deque

log: list[str] = []


class P:
    def __init__(self, v: int) -> None:
        self.v = v

    def __eq__(self, other: object) -> bool:
        log.append(f"eq{self.v}")
        return isinstance(other, P) and self.v == other.v

    def __lt__(self, other: "P") -> bool:
        log.append(f"lt{self.v}")
        return self.v < other.v

    def __le__(self, other: "P") -> bool:
        log.append(f"le{self.v}")
        return self.v <= other.v

    def __gt__(self, other: "P") -> bool:
        log.append(f"gt{self.v}")
        return self.v > other.v

    def __ge__(self, other: "P") -> bool:
        log.append(f"ge{self.v}")
        return self.v >= other.v


def show(name: str, r: bool) -> None:
    print(name, r, log)
    log.clear()


a = deque([P(1), P(2), P(3)])
b = deque([P(1), P(5), P(3)])
c = deque([P(1), P(2)])
show("eq", a == b)
show("ne", a != b)
show("lt", a < b)
show("le", a <= b)
show("gt", a > b)
show("ge", a >= b)
show("eq-len", a == c)
show("ne-len", a != c)
show("lt-prefix", c < a)
show("ge-prefix", c >= a)
show("gt-longer", a > c)
show("self-eq", a == a)
show("self-ne", a != a)
show("self-lt", a < a)
show("self-le", a <= a)
same = P(7)
d1 = deque([same, P(8)])
d2 = deque([same, P(8)])
show("identity", d1 == d2)
show("empty", deque[P]() < deque([P(0)]))


class M:
    def __init__(self, v: int, how: str) -> None:
        self.v = v
        self.how = how

    def __eq__(self, other: object) -> bool:
        # ("differ": the pair differs, so that no read follows the mutation)
        log.append(f"eq{self.v}")
        if self.how != "" and len(target) > 0:
            target[0].append(M(9, ""))
        return self.how != "differ"

    def __lt__(self, other: "M") -> bool:
        log.append(f"lt{self.v}")
        return self.v < other.v


target: list[deque[M]] = []
for op in ["<", "==", "!=", ">="]:
    for which in ["right", "left"]:
        x = deque([M(1, "append")])
        y = deque([M(2, ""), M(3, "")]) if op == "<" else deque([M(2, "")])
        target.clear()
        target.append(y if which == "right" else x)
        try:
            if op == "<":
                r = x < y
            elif op == "==":
                r = x == y
            elif op == "!=":
                r = x != y
            else:
                r = x >= y
            print(op, which, r, log)
        except RuntimeError as e:
            print(op, which, "RuntimeError", e, log)
        log.clear()
for op in ["<", "==", "!="]:
    x = deque([M(1, "differ")])
    y = deque([M(2, "")])
    target.clear()
    target.append(y)
    print(op, "differ", x < y if op == "<" else x == y if op == "==" else x != y, log, len(y))
    log.clear()


class N:
    # (its own __ne__, which != of two deques calls for the pair that differs)
    def __init__(self, v: int) -> None:
        self.v = v

    def __eq__(self, other: object) -> bool:
        log.append(f"eq{self.v}")
        return isinstance(other, N) and self.v == other.v

    def __ne__(self, other: object) -> bool:
        log.append(f"ne{self.v}")
        return not (isinstance(other, N) and self.v == other.v)


n1 = deque([N(1), N(2)])
n2 = deque([N(1), N(3)])
show("own-ne", n1 != n2)
show("own-eq", n1 == n2)
show("own-ne-same", n1 != deque([N(1), N(2)]))
