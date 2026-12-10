# pystachy: dynamic-any
# A call whose result only arithmetic reads, of a function whose declared return type is a
# union, still hands back the returned field's object: a later read sees that one object.
from typing import Any


class P:
    def __init__(self, n: int) -> None:
        self.n = n


def same(a: Any, b: Any) -> bool:
    return a is b


def either(p: P) -> int | float:
    return p.n


def main() -> None:
    p = P(int("4000000000000"))
    s = either(p) + 1
    e = either(p)
    print(s, same(e, p.n), same(e, either(p)))


main()
