# A generator expression's loop variable is a local of its frame: suspended, it keeps the item it
# is bound to alive across a collection, as CPython's does (#2154), until the next item rebinds it.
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


def fresh() -> Iterator[Node]:
    for k in range(3):
        yield Node()


def mark(x: Node) -> int:
    note(x)
    return len(refs)


def run() -> None:
    g = (mark(x) for x in fresh())
    print(next(g), churn(), alive(0))
    print(next(g), churn(), alive(0), alive(1))
    print(list(g), churn(), alive(2))


run()
