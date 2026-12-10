# error: <bound method P.f> as a value of Callable[[], int] is not supported: a method read from a protocol value is bound to that value, where CPython binds it to the value's object, so == would compare it otherwise (call it, or pass a lambda that calls it)
from typing import Callable, Protocol


class P(Protocol):
    def f(self) -> int: ...


class C:
    def f(self) -> int:
        return 1


c = C()
p: P = c
q: P = c
# CPython: True (both are methods bound to c)
a: Callable[[], int] = p.f
b: Callable[[], int] = q.f
print(a == b)
