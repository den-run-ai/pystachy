# error: protocol_class_call.py:16: error: P.value(...) through Protocol P itself is not supported: CPython runs the protocol's own method body there, not the object's method (call it on the value, o.value(...))
from typing import Protocol


class P(Protocol):
    def value(self) -> int:
        return 10


class C:
    def value(self) -> int:
        return 20


def check(p: P) -> None:
    print(P.value(p), p.value())  # CPython: 10 20


check(C())
