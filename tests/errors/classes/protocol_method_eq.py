# error: '==' of <bound method P.f> is not supported: a method read from a protocol value is bound to that value, where CPython binds it to the value's object, so == would compare it otherwise (call it, or pass a lambda that calls it)
from typing import Protocol


class P(Protocol):
    def f(self) -> int: ...


class C:
    def f(self) -> int:
        return 1


c = C()
p: P = c
q: P = c
# CPython: True (bound methods of one object and function are equal); the two values of P
# are two boxes of that object
print(p.f == q.f)
