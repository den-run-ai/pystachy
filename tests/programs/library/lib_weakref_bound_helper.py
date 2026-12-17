# A weak reference that a helper makes to the caller's local, and a parameter that holds the
# only reference to its argument: each binding keeps the object until its function returns (#2148)
import gc
import weakref


class Node:
    pass


def churn() -> int:
    junk = [Node() for i in range(50000)]
    gc.collect()
    return len(junk)


def watch(o: Node) -> "weakref.ref[Node]":
    return weakref.ref(o)


def caller() -> None:
    a = Node()
    r = watch(a)
    n = churn()
    print("caller", r() is None, n)


def param(o: Node) -> bool:
    r = weakref.ref(o)
    churn()
    return r() is None


caller()
print("param", param(Node()))
