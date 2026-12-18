# A finished generator holds neither the value sent into it last nor the exception thrown into it
# last, as CPython keeps neither (#2174): where send() or throw() makes it raise out of itself,
# skipping the sender's own clearing, an object holding the generator keeps them no longer. Each
# case runs its generator in a deep, non-tail recursive frame, below the frames that its check
# collects from (rt_list_vacated.py's populate), even where every value stays in memory (-O0)
import gc
import weakref
from collections.abc import Generator


class Node:
    pass


class Holder:
    def __init__(self, g: Generator[int, Node, None], node: Node) -> None:
        self.g = g
        self.node = node


def churn() -> int:
    junk: list[Node] = []
    for _ in range(1000):
        junk.append(Node())
    gc.collect()
    return len(junk)


def taking(refs: list[weakref.ref[Node]]) -> Generator[int, Node, None]:
    got = yield 1
    if got is not None:
        raise ValueError("took")
    yield 2


def ignoring(refs: list[weakref.ref[Node]]) -> Generator[int, Node, None]:
    yield 1
    raise ValueError("ignored")


class Boom(Exception):
    def __init__(self, node: Node) -> None:
        super().__init__("boom")
        self.node = node


def thrown(refs: list[weakref.ref[Node]]) -> Generator[int, Node, None]:
    try:
        yield 1
    except Boom:
        raise ValueError("thrown")
    yield 2


def run(case: str, refs: list[weakref.ref[Node]]) -> Holder:
    h = Holder(taking(refs) if case == "sent" else ignoring(refs) if case == "sent unread" else thrown(refs), Node())
    next(h.g)
    n = Node()
    refs.append(weakref.ref(n))
    try:
        if case == "thrown":
            h.g.throw(Boom(n))
        else:
            h.g.send(n)
    except ValueError as e:
        print(case, e)
    return h


def deep(case: str, refs: list[weakref.ref[Node]], depth: int) -> Holder:
    if depth > 0:
        h = deep(case, refs, depth - 1)
        if h.node is None:  # (not a tail call)
            raise ValueError("no node")
        return h
    return run(case, refs)


for case in ["sent", "sent unread", "thrown"]:
    refs: list[weakref.ref[Node]] = []
    h = deep(case, refs, 40)
    churn()
    print(case, [r() is None for r in refs], next(h.g, None) is None, h.node is not None)
