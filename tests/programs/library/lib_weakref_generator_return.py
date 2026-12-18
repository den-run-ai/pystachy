# A generator's return value goes to the StopIteration of the step that finishes it, or to the
# yield from that delegates to it, and the generator keeps no reference to it (#2174): once that
# step's consumer discards it, an object holding the finished generator, or a local bound to it,
# keeps it no longer. Each case finishes its generator in a deep, non-tail recursive frame, below
# the frames that its check collects from (rt_list_vacated.py's populate), even where every value
# stays in memory (-O0)
import gc
import weakref
from collections.abc import Generator


class Node:
    pass


class Holder:
    def __init__(self, g: Generator[Node, str, Node], node: Node) -> None:
        self.g = g
        self.node = node


def churn() -> int:
    junk: list[Node] = []
    for _ in range(1000):
        junk.append(Node())
    gc.collect()
    return len(junk)


def returning(refs: list[weakref.ref[Node]]) -> Generator[Node, str, Node]:
    n = Node()
    refs.append(weakref.ref(n))
    yield Node()
    return n


def catching(refs: list[weakref.ref[Node]]) -> Generator[Node, str, Node]:
    n = Node()
    refs.append(weakref.ref(n))
    try:
        yield Node()
    except ValueError:
        return n
    return Node()


def sent(refs: list[weakref.ref[Node]]) -> Generator[Node, str, Node]:
    n = Node()
    refs.append(weakref.ref(n))
    got = yield Node()
    if got == "one":
        return n
    return Node()


def delegating(refs: list[weakref.ref[Node]]) -> Generator[Node, str, Node]:
    r = yield from returning(refs)
    if r is None:  # (r is the inner generator's return value, held until this one returns)
        print("no value")
    return Node()


def run(case: str, refs: list[weakref.ref[Node]]) -> Holder:
    if case == "for":
        h = Holder(returning(refs), Node())
        for x in h.g:
            pass
        return h
    if case == "next":
        h = Holder(returning(refs), Node())
        next(h.g)
        try:
            next(h.g)
        except StopIteration:
            print("stopped")
        return h
    if case == "next default":
        h = Holder(returning(refs), Node())
        while next(h.g, None) is not None:
            pass
        return h
    if case == "send":
        h = Holder(sent(refs), Node())
        next(h.g)
        try:
            h.g.send("one")
        except StopIteration:
            print("stopped")
        return h
    if case == "thrown":
        h = Holder(catching(refs), Node())
        next(h.g)
        try:
            h.g.throw(ValueError("thrown"))
        except StopIteration:
            print("stopped")
        return h
    if case == "list":
        h = Holder(returning(refs), Node())
        print(len(list(h.g)))
        return h
    h = Holder(delegating(refs), Node())
    for x in h.g:
        pass
    return h


def deep(case: str, refs: list[weakref.ref[Node]], depth: int) -> Holder:
    if depth > 0:
        h = deep(case, refs, depth - 1)
        if h.node is None:  # (not a tail call)
            raise ValueError("no node")
        return h
    return run(case, refs)


def finish(g: Generator[Node, str, Node], depth: int) -> int:
    if depth > 0:
        n = finish(g, depth - 1)
        return n + 1
    k = 0
    for x in g:
        k += 1
    return k


def local(refs: list[weakref.ref[Node]]) -> None:
    # (a local bound to the generator, which it outlives: its return value is not kept with it)
    g = returning(refs)
    print("local", finish(g, 40))
    churn()
    print("local", [r() is None for r in refs], next(g, None) is None)


for case in ["for", "next", "next default", "send", "thrown", "list", "yield from"]:
    refs: list[weakref.ref[Node]] = []
    h = deep(case, refs, 40)
    churn()
    print(case, [r() is None for r in refs], next(h.g, None) is None, h.node is not None)
refs2: list[weakref.ref[Node]] = []
local(refs2)
