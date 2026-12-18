# pystachy: dynamic-any
# A number assigned to a slice of a bytearray held in Any raises CPython's TypeError before it
# is iterated: an object of a class with __index__, __int__ or __float__ (also one that can be
# iterated, or that inherits the method), a complex number, a bool or a float, typed or in Any,
# also a union's member (PyNumber_Check in bytearray_ass_subscript).
from typing import Any


class Idx:
    def __index__(self) -> int:
        print("Idx.__index__")
        return 65


class IdxIter:
    def __index__(self) -> int:
        print("IdxIter.__index__")
        return 65

    def __iter__(self):
        print("IdxIter.__iter__")
        return iter([66])


class Sub(IdxIter):
    pass


class IntIter:
    def __int__(self) -> int:
        return 1

    def __iter__(self):
        print("IntIter.__iter__")
        return iter([67])


class FloatIter:
    def __float__(self) -> float:
        return 1.5

    def __iter__(self):
        print("FloatIter.__iter__")
        return iter([68])


class Seq:
    def __iter__(self):
        return iter([69, 70])


def make(s: bytes) -> Any:
    return bytearray(s)


def box(x: object) -> Any:
    return x


def pick(n: int) -> int | list[int]:
    return 5 if n > 0 else [71]


def store(ba: Any, name: str, v: Any) -> None:
    try:
        ba[0:1] = v
        print(name, "ok", ba)
    except TypeError as e:
        print(name, "TypeError", e)


def run() -> None:
    ba = make(b"xyz")
    for name, v in [("Idx", box(Idx())), ("IdxIter", box(IdxIter())), ("Sub", box(Sub())), ("IntIter", box(IntIter())), ("FloatIter", box(FloatIter())), ("complex", box(1j)), ("bool", box(True)), ("float", box(2.5)), ("Seq", box(Seq()))]:
        store(ba, name, v)
    try:
        ba[0:1] = IdxIter()
        print("typed IdxIter ok", ba)
    except TypeError as e:
        print("typed IdxIter TypeError", e)
    try:
        ba[0:1] = 1j
        print("typed complex ok", ba)
    except TypeError as e:
        print("typed complex TypeError", e)
    union_store(ba, 0)
    union_store(ba, 1)
    print(ba)


def union_store(ba: Any, n: int) -> None:
    try:
        ba[0:1] = pick(n)
        print("union", n, "ok", ba)
    except TypeError as e:
        print("union", n, "TypeError", e)


class Later:
    def __float__(self) -> float:
        return 2.0

    def __iter__(self):
        print("Later.__iter__")
        return iter([72])


def later() -> None:
    store(make(b"xyz"), "Later", box(Later()))


run()
later()
