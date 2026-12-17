# CPython builds typing.cast()'s first argument when the call runs, before it reads the value: a
# class whose statement has not run raises NameError, and a string is not evaluated at all.
import typing
from typing import cast

import castdefs
from castdefs import Count, Leaf, Node, Num, Part, T


def log(s: str) -> int:
    print("value", s)
    return 1


def fwd(x: int) -> int:
    return cast(Later, log("fwd"))


def quoted(x: int) -> int:
    return cast("Later", log("quoted")) + cast("list[Later]", x) + cast("Missing", x)


def parts(n: Node) -> int:
    p = cast(Part, n)
    q = cast(castdefs.Node, n)
    r = cast(T, n)
    s = cast("Leaf | None", n)
    return p.n + q.n + r.n + (s.n if s is not None else 0)


def below(x: int) -> int:
    return cast(Local, x) + cast(Count, x) + cast(Num, x)


try:
    print(fwd(1))
except NameError as e:
    print("NameError", e)
print(quoted(2))


class Later:
    pass


Local = int
print(fwd(3), below(4), parts(Leaf(5)), typing.cast(typing.Optional[int], 6))
print(cast(typing.List[int], [7]), cast("typing.Any", 8), cast(type, int) is int, cast(Leaf, Node(9)).n)
print(cast(dict[str, list[Node]], {}), cast(tuple[int, ...], (1, 2)), cast(typing.Literal["a", 1], "b"))
