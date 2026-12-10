# error: <bound method P.f> as a value of Callable[[int], int] is not supported: a method read from a protocol value is bound to that value, where CPython binds it to the value's object, so == would compare it otherwise (call it, or pass a lambda that calls it)
from typing import Callable, Protocol


class P(Protocol):
    def f(self, n: int) -> int: ...


class C:
    def f(self, n: int) -> int:
        return n * 10


def same(g: Callable[[int], int], h: Callable[[int], int]) -> bool:
    return g == h


c = C()
p: P = c
q: P = c
# CPython: True (both are methods bound to c); a lambda that calls p.f converts
print(same(p.f, q.f))
