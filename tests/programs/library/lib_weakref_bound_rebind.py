# A local bound again to a value of another type takes a new slot there: a return before that
# store keeps the old object alive, though nothing reads it after weakref.ref(), as CPython's
# frame does, and the store ends that binding (#2148; tools/test_typed_ir_compile.py checks that
# it clears the old slot, which a stale stack word could otherwise hide)
import gc
import weakref


class Node:
    pass


class Other:
    pass


def churn() -> int:
    junk = [Node() for i in range(1000)]
    return len(junk)


def rebound(stop: bool) -> None:
    a = Node()
    r = weakref.ref(a)
    if stop:
        churn()
        gc.collect()
        print("early", r() is None)
        return
    a = 1
    print("int", a)


def to_class() -> None:
    a = Node()
    r = weakref.ref(a)
    a = Other()
    print("other", a is None, r is None)


rebound(True)
rebound(False)
to_class()
