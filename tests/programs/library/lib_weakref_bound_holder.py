# An object that only a holder local reaches (a list, dict or tuple of it, a field, a closure's
# cell, an object or Protocol value) stays alive until the function returns, though nothing reads
# the holder after weakref.ref(), as CPython's frame keeps the holder until then (#2148)
import gc
import weakref
from collections.abc import Callable
from typing import Protocol


class O:
    def name(self) -> str:
        return "o"


class Box:
    def __init__(self, o: O) -> None:
        self.o = o


class Named(Protocol):
    def name(self) -> str: ...


def churn() -> int:
    junk = [O() for i in range(50000)]
    gc.collect()
    return len(junk)


def make(o: O) -> Callable[[], O]:
    return lambda: o


def in_list() -> None:
    xs = [O()]
    r = weakref.ref(xs[0])
    n = churn()
    print("list", r() is None, n)


def in_dict() -> None:
    d = {1: O()}
    r = weakref.ref(d[1])
    n = churn()
    print("dict", r() is None, n)


def in_tuple() -> None:
    t = (O(), 1)
    r = weakref.ref(t[0])
    n = churn()
    print("tuple", r() is None, n)


def in_field() -> None:
    b = Box(O())
    r = weakref.ref(b.o)
    n = churn()
    print("field", r() is None, n)


def in_closure() -> None:
    f = make(O())
    r = weakref.ref(f())
    n = churn()
    print("closure", r() is None, n)


def as_object() -> None:
    x: object = O()
    assert isinstance(x, O)
    r = weakref.ref(x)
    n = churn()
    print("object", r() is None, n)


def as_protocol() -> None:
    p: Named = O()
    assert isinstance(p, O)
    r = weakref.ref(p)
    n = churn()
    print("protocol", r() is None, n)


in_list()
in_dict()
in_tuple()
in_field()
in_closure()
as_object()
as_protocol()
