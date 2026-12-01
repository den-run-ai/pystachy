# pystachy: dynamic-any
# A static or class method read through an Any object or class is its value, as CPython's is:
# a static method is its function (o.sm is C.sm), a class method is bound to the class of the
# object (each read a new object, equal to another bound to that class), with their names.
from typing import Any


class C:
    k = 3

    @staticmethod
    def sm(x: int) -> int:
        return x + 1

    @classmethod
    def cm(cls, x: int) -> int:
        return x * cls.k


class D(C):
    k = 10


o: Any = C()
d: Any = D()
print(getattr(o, "sm", None) is None, getattr(o, "cm", None) is None)
print(o.sm(1), o.cm(2), d.cm(2))
f = o.sm
g = o.cm
h = d.cm
print(f(5), g(5), h(5), callable(f), o.sm is o.sm, o.sm is d.sm, o.cm == o.cm, o.cm is o.cm, o.cm == d.cm)
print(type(f).__name__, type(g).__name__, f.__name__, f.__qualname__, g.__qualname__, h.__qualname__, g.__module__)
cls: Any = C
print(cls.sm(2), cls.cm(2))
cs = cls.sm
cc = cls.cm
print(cs is o.sm, cc == o.cm, cs(1), cc(1), cc.__qualname__)
try:
    f()
except TypeError as error:
    print("TypeError", error)
