# pystachy: dynamic-any
# Each class's initializer boxes the next class's value, which a call through Any then constructs:
# the factory trial prepares each class that a prepared initializer boxes, as CPython constructs it.
from typing import Any
from chainmods import C1


def f(go: bool) -> None:
    C: Any = C1
    if go:
        q = C(1)
        print(q.m(), q.k(2).m(), q.k(2).k(3).m(), q.k(2).k(3).k(4).m())
        print(type(q.k(2).k(3).k(4)).__name__)
    print("done")


f(True)
