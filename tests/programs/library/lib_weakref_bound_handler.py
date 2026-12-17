# A handler of the same function reads the weak reference after a raise: the local still holds
# the object, which CPython's frame keeps until the function returns (#2148)
import gc
import weakref


class Node:
    pass


def churn() -> int:
    junk = [Node() for i in range(50000)]
    gc.collect()
    return len(junk)


def handled(n: int) -> None:
    a = Node()
    r = weakref.ref(a)
    try:
        if n > 0:
            raise ValueError("raised")
        print("no raise")
    except ValueError as e:
        churn()
        print("handler", e, r() is None)


handled(1)
