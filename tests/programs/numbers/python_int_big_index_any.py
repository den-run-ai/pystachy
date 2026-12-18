# pystachy: python-int
# pystachy: dynamic-any
# An Any index past 64 bits of a typed builtin sequence raises CPython's IndexError, which names
# the type of the value the index came from, after a sequence that is None raises TypeError (#2218).
from typing import Any


class Idx:
    def __init__(self, v: int) -> None:
        self.v = v

    def __index__(self) -> int:
        return self.v


def show(tag: str, e: Exception) -> None:
    print(tag, type(e).__name__, e)


def maybe(xs: list[int], keep: bool) -> list[int] | None:
    return xs if keep else None


for a in [2 ** 80, -(2 ** 80), Idx(2 ** 64), Idx(-(2 ** 70)), 1, Idx(-1)]:
    xs = [1, 2, 3]
    try:
        print(xs[a])
    except IndexError as e:
        show("list get", e)
    try:
        xs[a] = 4
    except IndexError as e:
        show("list set", e)
    try:
        xs[a] += 1
    except IndexError as e:
        show("list aug", e)
    try:
        del xs[a]
    except IndexError as e:
        show("list del", e)
    try:
        print("abc"[a])
    except IndexError as e:
        show("str", e)
    try:
        print(b"abc"[a])
    except IndexError as e:
        show("bytes", e)
    t = tuple(xs)
    try:
        print(t[a])
    except IndexError as e:
        show("tuple", e)
    try:
        print(maybe(xs, False)[a])
    except (IndexError, TypeError) as e:
        show("None", e)
    print(xs)
