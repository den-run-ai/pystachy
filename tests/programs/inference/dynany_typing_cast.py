# pystachy: dynamic-any
# typing.cast(Any, v) in a module that compiles Any dynamically is v as an Any value, as an
# annotated variable would hold it; cast() to another type returns v unchanged.
from typing import Any, cast


class Box:
    def __init__(self, n: int) -> None:
        self.n = n


def show(x: Any) -> str:
    return type(x).__name__


def from_any(a: Any) -> None:
    # cast() of an Any value checks and converts nothing: a value that is no T stays what it is
    b = cast(int, a)
    c = cast(Box, a)
    d = cast("list[int]", a)
    print(b, show(b), show(c), d, show(d), show(cast(Any, d)))


def main() -> None:
    b = Box(3)
    a = cast(Any, b)
    a = "now a str"
    c = cast(Any, 5)
    d = cast("list[Any]", [1, "a"])
    d.append(2.5)
    e = cast(dict[str, Any], {"k": 1})
    e["s"] = "t"
    print(a, c + 1, d, e, show(cast(Any, b)), cast(Box, b).n, cast(int, "s"))
    from_any("text")
    from_any(5)
    from_any([1, 2])
    n = 7
    s = cast(str, n)
    f: Any = cast(str, 3.5)
    print(s + 1, show(s), f, show(f))


main()
