# pystachy: dynamic-any
# A closure tests a variable of the function around it, calls a function that returns a number,
# and reads the variable, in a module that opts in to dynamic Any (#2277). The callee stores its
# result's identity box through a slot its caller passes (effect wB), which changes no cell,
# field or global, and the caller's store of that slot's first value changes none either. The
# typed-IR check forgot the test at both, as at any write of an object, and reported each read
# as unproved: an optional's, a subclass's, a union member's and a dynamic value's.
from typing import Any


class Node:
    pass


class Leaf(Node):
    def __init__(self, v: int) -> None:
        self.v = v


def num(x: int) -> int:
    return x + 1


def half(x: float) -> float:
    return x / 2


def optional(s: str | None) -> int:
    def g() -> int:
        if s is not None:
            k = num(1)
            return len(s) + k
        return 0
    return g()


def subclass(n: Node) -> int:
    def g() -> int:
        if isinstance(n, Leaf):
            k = num(2)
            return n.v + k
        return 0
    return g()


def member(u: int | str) -> int:
    def g() -> int:
        if isinstance(u, str):
            k = num(3)
            return len(u) + k
        return 0
    return g()


def dynamic(a: Any) -> float:
    def g() -> float:
        if isinstance(a, float):
            h = half(4.0)
            return a + h
        return 0.0
    return g()


print(optional("ab"), optional(None), subclass(Leaf(5)), subclass(Node()))
print(member("abc"), member(4), dynamic(1.5), dynamic("x"))
