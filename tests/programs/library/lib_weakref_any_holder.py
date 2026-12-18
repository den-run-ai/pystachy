# pystachy: dynamic-any
# An Any binding that holds an exhausted iterator or a finished generator keeps neither the
# iterator's container nor the generator's frame objects, as CPython drops both (#2174). Each is
# drained in a deep, non-tail recursive frame, below the frames that the check collects from
# (rt_list_vacated.py's populate), even where every value stays in memory (-O0)
import gc
import weakref
from collections.abc import Iterator
from typing import Any


class Node:
    pass


def churn() -> int:
    junk: list[Node] = []
    for _ in range(1000):
        junk.append(Node())
    gc.collect()
    return len(junk)


def raising(refs: list[weakref.ref[Node]]) -> Iterator[Node]:
    y = Node()
    refs.append(weakref.ref(y))
    yield y
    raise ValueError("raised")


def drained(generator: bool, refs: list[weakref.ref[Node]], depth: int) -> Any:
    if depth > 0:
        held = drained(generator, refs, depth - 1)
        if held is None:  # (not a tail call)
            raise ValueError("none")
        return held
    if generator:
        held: Any = raising(refs)
    else:
        nodes = [Node(), Node()]
        refs.append(weakref.ref(nodes[0]))
        refs.append(weakref.ref(nodes[1]))
        held = iter(nodes)
    n = 0
    try:
        for x in held:
            n += 1
    except ValueError as e:
        print("raised", e)
    print(n, end=" ")
    return held


for generator in [False, True]:
    refs: list[weakref.ref[Node]] = []
    held: Any = drained(generator, refs, 40)
    churn()
    print("generator" if generator else "list", [r() is None for r in refs], next(held, None) is None)
