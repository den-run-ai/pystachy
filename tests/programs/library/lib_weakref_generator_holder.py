# A generator that has finished holds none of its frame's objects, as CPython clears the frame of
# one that returns, raises, is closed or is thrown into, started or not, nor the value it yielded
# last (#2174): an object that holds the generator keeps none of them. Each case runs its
# generator in a deep, non-tail recursive frame, below the frames that its check collects from
# (rt_list_vacated.py's populate), even where every value stays in memory (-O0)
import gc
import weakref
from collections.abc import Generator


class Node:
    pass


class Holder:
    def __init__(self, g: Generator[Node, None, None], node: Node) -> None:
        self.g = g
        self.node = node


def churn() -> int:
    junk: list[Node] = []
    for _ in range(1000):
        junk.append(Node())
    gc.collect()
    return len(junk)


def raising(refs: list[weakref.ref[Node]]) -> Generator[Node, None, None]:
    y = Node()
    refs.append(weakref.ref(y))
    yield y
    raise ValueError("raised")


def waiting(a: Node, refs: list[weakref.ref[Node]]) -> Generator[Node, None, None]:
    b = Node()
    refs.append(weakref.ref(b))
    yield b
    yield a


def returning(refs: list[weakref.ref[Node]]) -> Generator[Node, None, None]:
    c = Node()
    refs.append(weakref.ref(c))
    yield c
    last = Node()
    refs.append(weakref.ref(last))
    yield last


def guarded(refs: list[weakref.ref[Node]]) -> Generator[Node, None, None]:
    d = Node()
    refs.append(weakref.ref(d))
    try:
        yield d
    finally:
        refs.append(weakref.ref(Node()))


def made(refs: list[weakref.ref[Node]]) -> Holder:
    a = Node()
    refs.append(weakref.ref(a))
    return Holder(waiting(a, refs), Node())


def run(case: str, refs: list[weakref.ref[Node]]) -> Holder:
    if case == "raised":
        h = Holder(raising(refs), Node())
        try:
            for x in h.g:
                pass
        except ValueError as e:
            print("raised", e)
        return h
    if case == "returned":
        h = Holder(returning(refs), Node())
        for x in h.g:
            pass
        return h
    if case == "closed guarded":
        h = Holder(guarded(refs), Node())
        refs.append(weakref.ref(next(h.g)))
        h.g.close()
        return h
    h = made(refs)
    if not case.endswith(" new"):
        refs.append(weakref.ref(next(h.g)))
    if case.startswith("thrown"):
        try:
            h.g.throw(ValueError(case))
        except ValueError as e:
            print("thrown", e)
    elif case.startswith("closed"):
        h.g.close()
    return h


def deep(case: str, refs: list[weakref.ref[Node]], depth: int) -> Holder:
    if depth > 0:
        h = deep(case, refs, depth - 1)
        if h.node is None:  # (not a tail call)
            raise ValueError("no node")
        return h
    return run(case, refs)


# (suspended: a generator not yet finished keeps its frame, as CPython's: the check sees one kept)
for case in ["raised", "returned", "suspended", "closed", "closed new", "thrown", "thrown new", "closed guarded"]:
    refs: list[weakref.ref[Node]] = []
    h = deep(case, refs, 40)
    churn()
    print(case, [r() is None for r in refs], next(h.g, None) is None, h.node is not None)
