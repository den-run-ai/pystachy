# pystachy: dynamic-any
# A NamedTuple held in Any reaches another object's reflected method as itself: tuple's + and *
# decline that object, so CPython calls its __radd__ or __rmul__ with the NamedTuple, not with
# the tuple of its fields.
from typing import Any, NamedTuple


class N(NamedTuple):
    x: int


class R:
    def __radd__(self, o: Any) -> str:
        return "radd " + type(o).__name__ + " " + str(o.x)

    def __rmul__(self, o: Any) -> str:
        return "rmul " + type(o).__name__ + " " + str(o.x)


a: Any = N(2)
b: Any = R()
print(a + b)
print(a * b)
c: Any = a
c += b
print(c)
