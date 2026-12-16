# error: protocol_isinstance_local.py:18: error: isinstance() of a value of P is only supported with the program's classes as its second argument (or a tuple of them): the object's class is known only when the program runs
from typing import Protocol


class P(Protocol):
    pass


class A:
    pass


class B(A):
    pass


def check(p: P, A: type[A]) -> bool:
    return isinstance(p, A)  # (the parameter A, which holds B in the second call)


print(check(A(), A), check(A(), B))  # CPython: True False
