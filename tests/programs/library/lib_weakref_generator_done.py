# A finished generator holds none of its locals, as CPython's finished frame holds none, though
# the generator object is still bound (#2148: its locals are not kept to its end)
import gc
import weakref
from collections.abc import Iterator


class Node:
    pass


refs: list[weakref.ref[Node]] = []


def gen() -> Iterator[int]:
    a = Node()
    refs.append(weakref.ref(a))
    yield 1
    yield 2


def churn() -> int:
    junk = [Node() for i in range(50000)]
    gc.collect()
    return len(junk)


def run() -> None:
    g = gen()
    print(next(g), next(g), next(g, 0))
    n = churn()
    print("finished", refs[0]() is None, n)


run()
