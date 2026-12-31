# pystachy: dynamic-any
# As lib_weakref_generator_rebound.py, in a module that opts in to dynamic Any, compiled ahead of time
# too: once the generator finishes, no copy of its kept local's object outlives its frame (#2154).
# A suspended generator's local that is bound again no longer holds its old object, which dies as
# CPython's does, while the new binding stays alive across the yields after it (#2154); a deleted
# one holds nothing. (A binding that a later statement of the generator replaces or deletes is
# not kept across the yields before that statement, as #2164 leaves a function's.)
import gc
import weakref
from collections.abc import Iterator


class Node:
    pass


refs: list[weakref.ref[Node]] = []


def churn() -> int:
    junk = [Node() for i in range(1000)]
    gc.collect()
    return len(junk)


def note(x: Node) -> None:
    refs.append(weakref.ref(x))


def alive(i: int) -> bool:
    # (in a frame of its own: the object it reads is no temporary of the caller's afterwards)
    return refs[i]() is not None


def rebound() -> Iterator[str]:
    a = Node()
    note(a)
    yield "first"
    a = Node()
    note(a)
    yield "rebound"
    yield "again"


def deleted() -> Iterator[str]:
    b = Node()
    note(b)
    yield "bound"
    del b
    yield "deleted"


def run() -> None:
    g = rebound()
    print(next(g), churn())
    print(next(g), churn(), alive(0), alive(1))
    print(next(g), churn(), alive(0), alive(1))
    print(next(g, "done"), churn(), alive(1))
    d = deleted()
    print(next(d), churn())
    print(next(d), churn(), alive(2))
    print(next(d, "done"))


run()
