# pystachy: dynamic-any
# Comparisons through Any of deques whose items no box holds (typed lists, dicts or tuples of other
# item types, exceptions): their items are compared in their own layouts, at every depth, as
# deque_richcompare compares them (identity first, the first pair that differs compared again, a
# mutation raising RuntimeError)
from collections import deque
from typing import Any

log: list[str] = []
target: list[Any] = []


class P:
    def __init__(self, v: int, clear: bool = False) -> None:
        self.v = v
        self.clear = clear

    def __eq__(self, other: Any) -> bool:
        log.append(f"P{self.v}")
        if self.clear and len(target) > 0:
            target[0].clear()
        return self.v == other.v


class Q:
    def __init__(self, v: int) -> None:
        self.v = v

    def __eq__(self, other: Any) -> bool:
        log.append(f"Q{self.v}")
        return self.v == other.v


class E1(Exception):
    def __eq__(self, other: object) -> bool:
        log.append("E1")
        return True


class E2(Exception):
    pass


def show(name: str, f: Any) -> None:
    try:
        print(name, f(), log)
    except (RuntimeError, TypeError) as e:
        print(name, type(e).__name__, e, log)
    log.clear()


def both(name: str, x: Any, y: Any) -> None:
    show(f"{name} ==", lambda: x == y)
    show(f"{name} !=", lambda: x != y)
    show(f"{name} == reflected", lambda: y == x)


def main() -> None:
    x: Any = deque([[1]])
    both("lists", x, deque([[1.0]]))
    both("lists length", x, deque([[2.0], [3.0]]))
    both("dicts", deque([{"a": 1}, {"b": 2}]), deque([{"a": 1.0}, {"b": 2.5}]))
    both("objects", deque([[P(1)], [P(2)]]), deque([[Q(1)], [Q(3)]]))
    both("objects equal", deque([[P(1)], [P(2)]]), deque([[Q(1)], [Q(2)]]))
    both("nested", deque([[[P(1)]], [[P(2)]]]), deque([[[Q(1)]], [[Q(2)]]]))
    both("nested differ", deque([[[P(1)]], [[P(2)]]]), deque([[[Q(1)]], [[Q(3)]]]))
    both("dict values", deque([{"a": P(1)}]), deque([{"a": Q(2)}]))
    both("tuples", deque([(P(1), 2)]), deque([(Q(1), 2)]))
    e: Any = deque([E1()])
    f: Any = deque([E2()])
    g: Any = deque([E2(), E2()])
    show("exceptions <", lambda: e < f)
    show("exceptions >=", lambda: f >= e)
    show("exceptions length <", lambda: e < g)
    show("exceptions length >", lambda: e > g)
    for who in ["left", "right"]:
        a: Any = deque([[P(1, True)], [P(2)]])
        b: Any = deque([[Q(1)], [Q(2)]])
        target.clear()
        target.append(a if who == "left" else b)
        show(f"objects == {who} mutated", lambda: a == b)


main()
