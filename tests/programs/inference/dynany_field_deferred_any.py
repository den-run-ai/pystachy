# pystachy: dynamic-any
# A field whose __init__ value shows no type (a call of an unannotated function), which a method
# of its class assigns an Any value: dynamic from the start, as a field __init__ types is (#118)
from typing import Any


def pick(k):
    return k


class B:
    def __init__(self) -> None:
        self.v = pick(k=1)

    def put(self, a: Any) -> None:
        self.v = a


class C:
    def __init__(self) -> None:
        self.v = pick(k=1)

    def put(self, a: Any) -> None:
        self.v = a


class D:
    def __init__(self) -> None:
        self.w: Any = pick(k=1)


class E(D):
    def put(self, a: Any) -> None:
        self.w = a


b = B()
print(b.v + 1)
b.put("s")
print(b.v)
b.put(2.5)
print(b.v * 2)
c = C()
c.put(4)
print(c.v + 1)
e = E()
print(e.w + 1)
e.put("t")
print(e.w)
