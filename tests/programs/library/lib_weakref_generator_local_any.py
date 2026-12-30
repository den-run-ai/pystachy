# pystachy: dynamic-any
# As lib_weakref_generator_local.py, in a module that opts in to dynamic Any, compiled ahead of time
# too: once the generator finishes, no copy of its kept local's object outlives its frame (#2154).
# A suspended generator holds its bound locals, as CPython's frame does (#2154): a weak reference
# to a local's object stays alive across a yield and a collection while the name is bound, also
# for a parameter and a local of a method's generator, and dies once the generator finishes.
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


def gen(p: Node) -> Iterator[int]:
    a = Node()
    note(a)
    note(p)
    yield 1
    yield 2


class Holder:
    def walk(self) -> Iterator[int]:
        b = Node()
        note(b)
        for k in range(2):
            yield k


def run() -> None:
    g = gen(Node())
    print(next(g), churn(), alive(0), alive(1))
    print(next(g), churn(), alive(0), alive(1))
    print(next(g, None), churn(), alive(0), alive(1))
    w = Holder().walk()
    print(next(w), churn(), alive(2))
    print(list(w), churn(), alive(2))


run()
