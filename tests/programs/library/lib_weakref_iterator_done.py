# A binding of an iterator is not kept to its function's end (#2148 keeps other bindings): an
# exhausted iterator here may still hold the container that CPython's has dropped, as may the
# box of an Iterator value. tools/test_typed_ir_compile.py checks that none of these is kept
import gc
import typing
import weakref
from collections.abc import Iterator


class Node:
    pass


def churn() -> int:
    junk = [Node() for i in range(1000)]
    gc.collect()
    return len(junk)


def gen(nodes: list[Node]) -> Iterator[Node]:
    for x in nodes:
        yield x


def pick(flag: bool, nodes: list[Node]) -> typing.Iterator[Node]:
    if flag:
        return gen(nodes)
    return iter(nodes)


def lists() -> None:
    here = Node()
    nodes = [Node(), Node()]
    seen = [weakref.ref(nodes[0]), weakref.ref(nodes[1])]
    it = iter(nodes)
    del nodes
    n = 0
    for x in it:
        n += 1
    del x
    print("list", n, next(it, None) is None, len(seen), churn(), here is not None)


def values() -> None:
    here = Node()
    d = {1: Node(), 2: Node()}
    seen = [weakref.ref(d[1])]
    vi = iter(d.values())
    del d
    n = 0
    for v in vi:
        n += 1
    del v
    print("values", n, next(vi, None) is None, len(seen), churn(), here is not None)


def mixed(flag: bool) -> None:
    here = Node()
    nodes = [Node()]
    seen = [weakref.ref(nodes[0])]
    m = pick(flag, nodes)
    del nodes
    n = 0
    for y in m:
        n += 1
    del y
    print("mixed", flag, n, next(m, None) is None, len(seen), churn(), here is not None)


lists()
values()
mixed(False)
mixed(True)
