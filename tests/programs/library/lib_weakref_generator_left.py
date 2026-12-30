# A generator closed mid-iteration, one dropped unfinished and one that raised hold none of their
# locals afterwards, as CPython's cleared frames (#2154): each local's object, alive while the
# generator was suspended, dies at the next collection. (A list holds the generator that is
# dropped: a function's binding is kept to its last read, not to a del, #2164.)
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


def gen() -> Iterator[int]:
    a = Node()
    note(a)
    yield 1
    yield 2


def raising() -> Iterator[int]:
    a = Node()
    note(a)
    yield 1
    raise ValueError("raised")


def run() -> None:
    c = gen()
    print(next(c), churn(), alive(0))
    c.close()
    print("closed", churn(), alive(0))
    held = [gen()]
    print(next(held[0]), churn(), alive(1))
    held.clear()
    print("dropped", churn(), alive(1))
    r = raising()
    print(next(r), churn(), alive(2))
    try:
        next(r)
    except ValueError as e:
        print("caught", e)
    print("raised", churn(), alive(2))


run()
