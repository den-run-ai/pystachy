# A local bound again to a value of another type takes a new slot there: a return before that
# store keeps the old object alive, though nothing reads it after weakref.ref(), as CPython's
# frame does, and the store ends that binding (#2148; tools/test_typed_ir_compile.py checks that
# it clears the old slot, which a stale stack word could otherwise hide: in each function, where
# unionslots splits the new slot too, and in kernel's version for its known callback, which keeps
# no slot of a name that del unbinds; where charslots drops the new slot's store, nothing is kept)
import gc
from typing import Callable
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


def num(k: int) -> int | float:
    if k > 0:
        return k
    return 0.5


def to_union(k: int) -> None:
    a = Node()
    r = weakref.ref(a)
    a = num(k)
    print("union", a, r is None)


def to_char(s: str) -> None:
    a = Node()
    r = weakref.ref(a)
    a = s[0]
    if a == "x":
        print("char x", r is None)
    else:
        print("char", r is None)


def double(x: int) -> int:
    return x * 2


def kernel(f: Callable[[int], int], n: int) -> int:
    a = Node()
    r = weakref.ref(a)
    a = 1
    b = Node()
    del b
    t = 0
    for i in range(n):
        t += f(i)
    print("kernel", a, t, r is None)
    return t


rebound(True)
rebound(False)
to_class()
to_union(2)
to_union(0)
to_char("xy")
to_char("ab")
kernel(double, 4)
