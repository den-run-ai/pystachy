# pystachy: dynamic-any
# Indirect calls of the operator and the explicitly named method must
# preserve numeric identity and optional arguments.
from typing import Any, Protocol


class P(Protocol):
    def __getitem__(self, index: int) -> int: ...
    def __call__(self, n: int | None) -> int: ...


class C:
    def __getitem__(self, i: int) -> int:
        return i

    def __call__(self, n: int | None) -> int:
        return -1 if n is None else n


def check(p: P, n: int) -> None:
    obj: Any = n
    saved = p.__getitem__
    print(p[n] is obj, p.__getitem__(n) is obj, saved(n) is obj)
    print(p(None), p.__call__(None), p(n))


check(C(), int("1200"))
