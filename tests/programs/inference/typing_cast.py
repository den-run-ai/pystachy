# typing.cast(T, v) returns v unchanged, whatever T says: T types what v leaves open, and is the
# static type where v is a value of it as it is (a base class, T | None, a union holding it).
import typing
from typing import Any, Optional, TypeVar, cast

T = TypeVar("T")
CT = TypeVar("CT", bound="C")
Row = list[float]


class A:
    def __init__(self, n: int) -> None:
        self.n = n


class B(A):
    pass


class C:
    def __init__(self, n: int) -> None:
        self.n = n

    def copy(self: CT, n: int = 0) -> CT:
        m = C(n)
        return cast(CT, m)


def ident(x: T, y: T) -> T:
    return cast(T, y)


def first(xs: list[int]) -> int:
    return cast(int, xs[0])


def base(b: B) -> A:
    a = cast(A, b)
    a = A(b.n + 1)
    return a


def maybe(b: B) -> Optional[B]:
    r = cast("B | None", b)
    r = None
    return r


def main() -> None:
    x = cast(int, 5)
    y = cast("str", "a")
    z = cast(list[float], [])
    z.append(1.5)
    w = typing.cast(Row, [])
    w.append(2.5)
    lie = cast(str, 7)
    f = cast(float, 1)
    d = cast("dict[str, list[int]]", {})
    d["k"] = [1]
    opt = cast("int | None", None)
    keys = cast("dict[str, int | None]", dict.fromkeys(["a", "b"]))
    print(x, y, z, w, lie + 1, f, type(f).__name__, d, opt, keys, first([4, 5]))
    c = C(1).copy(5)
    print(type(c).__name__, c.n, ident(1, 2), ident("a", "b"))
    print(base(B(3)).n, maybe(B(1)), cast(Any, 3), cast(B, B(9)).n)
    u = cast(int | str, 4)
    u = "s"
    print(u, cast(list[Any], [1, 2]), cast(Optional[int], 3))


main()
