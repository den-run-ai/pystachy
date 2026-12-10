# error: <bound method P.f> as a value of Any is not supported: a method read from a protocol value is bound to that value, where CPython binds it to the value's object, so == would compare it otherwise (call it, or pass a lambda that calls it)
from typing import Protocol


class P(Protocol):
    def f(self) -> int: ...


class C:
    def f(self) -> int:
        return 1


c = C()
p: P = c
# CPython: True (o is a method bound to c)
o: object = p.f
print(o == c.f)
