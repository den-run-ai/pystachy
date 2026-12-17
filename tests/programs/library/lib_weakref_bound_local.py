# A local keeps its object alive until its function returns, though nothing reads it after
# weakref.ref(), as CPython's frame keeps it until the name is bound again or the function
# returns (#2148)
import gc
import weakref


class Node:
    pass


def churn() -> int:
    junk = [Node() for i in range(50000)]
    gc.collect()
    return len(junk)


def bound() -> None:
    a = Node()
    r = weakref.ref(a)
    n = churn()
    print("bound", r() is None, n)


bound()
