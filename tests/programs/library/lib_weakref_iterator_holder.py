# An exhausted list, tuple, dict or set iterator holds its container no longer, as CPython's
# drops it (#2174): what holds the iterator (an object of Holder, then a global) does not keep the
# container's items. Each case makes and drains its iterator in a deep, non-tail recursive frame,
# below the frames that its check collects from, so that no stale word of an item reaches them
# (rt_list_vacated.py's populate), even where every value stays in memory (-O0)
import gc
import weakref
from collections.abc import Iterator


class Node:
    pass


class Holder:
    def __init__(self, it: Iterator[Node], node: Node) -> None:
        self.it = it
        self.node = node


def churn() -> int:
    junk: list[Node] = []
    for _ in range(1000):
        junk.append(Node())
    gc.collect()
    return len(junk)


def items(k: int, refs: list[weakref.ref[Node]]) -> Iterator[Node]:
    a = Node()
    b = Node()
    refs.append(weakref.ref(a))
    refs.append(weakref.ref(b))
    if k == 0:
        return iter([a, b])
    if k == 1:
        return iter((a, b))
    if k == 2:
        return iter({1: a, 2: b}.values())
    if k == 3:
        return iter({a: 1, b: 2})
    if k == 4:
        return iter({a, b})
    return iter(frozenset([a, b]))


def drained(k: int, refs: list[weakref.ref[Node]], trail: list[int], depth: int) -> Iterator[Node]:
    if depth == 0:
        h = Holder(items(k, refs), Node())
        for x in h.it:
            trail.append(0)
        return h.it
    it = drained(k, refs, trail, depth - 1)
    trail.append(depth)  # (not a tail call)
    return it


for k, name in enumerate(["list", "tuple", "dict values", "dict keys", "set", "frozenset"]):
    refs: list[weakref.ref[Node]] = []
    trail: list[int] = []
    held = drained(k, refs, trail, 40)
    churn()
    print(name, len(trail), [r() is None for r in refs], next(held, None) is None)
