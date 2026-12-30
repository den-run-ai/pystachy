# pystachy: dynamic-any
# Lambdas that own the cell of a number they capture, in a module that opts in to dynamic Any
# (#2279): a lambda returned by a lambda, one holding a comprehension, a list of them and a
# default. A cell is sized as its closures read it, two words and an identity box where Any
# values cross it, so the inner read is the same object as the outer one, as in CPython.
from typing import Any, Callable


def _same(a: Any, b: Any) -> bool:
    return a is b


print((lambda x: (lambda: _same(x, x)))(5.0)())
print((lambda x: (lambda: _same(x, x)))(5)())
print((lambda x: [_same(x, x) for _ in range(2)])(2.5))
print((lambda x: sum([x for _ in range(3)]))(1.5))
print((lambda x: (lambda y: x + y))(1.5)(2.0), (lambda x: (lambda y: x * y))(3)(4))
fs: list[Callable[[], float]] = [(lambda v: (lambda: v * 2))(float(i)) for i in range(3)]
print([h() for h in fs])
print((lambda x, k=2.0: (lambda: x * k))(1.5)())


def f(x: float) -> bool:
    g = lambda: _same(x, x)
    return g()


print(f(5.0))
