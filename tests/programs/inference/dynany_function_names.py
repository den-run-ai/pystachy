# pystachy: dynamic-any
# __name__, __qualname__ and __module__ of a function value held in Any: a def's, a closure's,
# a lambda's and a bound method's, as CPython's function and method objects give them, and a
# builtin method's, named by its object's type, whose __module__ is None.
from typing import Any


def g() -> None:
    pass


def outer() -> Any:
    def inner(x: Any) -> Any:
        return x
    return inner


class C:
    def get(self) -> int:
        return 1


xs: Any = [1]
st: Any = "s"
n: Any = True
tu: Any = (1,)
di: Any = {}
fs: list[Any] = [g, outer(), C().get, xs.append, st.upper, n.bit_length, tu.count, di.get]
for f in fs:
    print(f.__name__, f.__qualname__, f.__module__, getattr(f, "__name__", None))
lam: Any = lambda: 0
print(lam.__name__, lam.__qualname__)
