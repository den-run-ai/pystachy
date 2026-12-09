# pystachy: dynamic-any
# == of a typed dict and a dict held as an Any value reads both in place, as CPython's
# dict_equal does (#1996): a value's __eq__ that changes or clears the typed dict during the
# comparison is seen by the rest of it, in either order, with the dict as an Any value or as a
# dict[Any, Any]; a value's __eq__ that drops the last reference to the Any value's dict leaves it
# alive until the comparison ends
from typing import Any


class Val:
    def __init__(self, v: int) -> None:
        self.v = v

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Val):
            return NotImplemented
        return self.v == other.v

    def __repr__(self) -> str:
        return f"Val({self.v})"


d: dict[str, Val] = {"a": Val(1), "b": Val(2)}
n: dict[str, int] = {"a": 1, "b": 2}


class Mut:
    def __eq__(self, other: object) -> bool:
        print("Mut.__eq__", type(other).__name__)
        d["b"] = Val(3)
        n["b"] = 3
        return True


class Clear:
    def __eq__(self, other: object) -> bool:
        print("Clear.__eq__", type(other).__name__)
        d.clear()
        return True


class Drop:
    def __eq__(self, other: object) -> bool:
        global w
        w = 0
        junk = [[i] for i in range(2000)]
        return len(junk) > 0


def reset() -> None:
    d.clear()
    d["a"] = Val(1)
    d["b"] = Val(2)
    n["b"] = 2


x: Any = {"a": Mut(), "b": Val(3)}
print("x == d", x == d)
reset()
print("d == x", d == x)
reset()
print("d != x", d != x)
xd: dict[Any, Any] = {"a": Mut(), "b": Val(3)}
reset()
print("xd == d", xd == d)
reset()
print("d == xd", d == xd)
y: Any = {"a": Mut(), "b": 3}
reset()
print("n == y", n == y)
reset()
print("y == n", y == n)
z: Any = {"a": Clear(), "b": Val(2)}
reset()
print("d == z", d == z, d)
reset()
print("z == d", z == d, d)
w: Any = {"a": Drop(), "b": Val(2)}
reset()
print("d == w", d == w)
w = {"a": Drop(), "b": Val(2)}
print("w == d", w == d, w)
