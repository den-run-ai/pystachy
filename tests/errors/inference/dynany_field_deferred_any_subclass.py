# error: cannot infer the type of field 'w': a store typed it int, and this one assigns it a dynamic value; annotate it (self.w: Any = ...)
# pystachy: dynamic-any
# A field whose __init__ value shows no type, typed int by that store, which a method of a
# subclass assigns an Any value: only its own class's methods make it dynamic from the start, so
# an error, as before such fields were typed by their first store; CPython prints t (#118)
from typing import Any


def pick(k):
    return k


class B:
    def __init__(self) -> None:
        self.w = pick(k=1)


class S(B):
    def putw(self, a: Any) -> None:
        self.w = a


s = S()
s.putw("t")
print(s.w)
