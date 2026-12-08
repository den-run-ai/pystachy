# pystachy: dynamic-any
# A sequence pattern of an Any subject tests a NamedTuple's length with its class's __len__, then
# unpacks its fields before any subpattern runs, as CPython's UNPACK_SEQUENCE and UNPACK_EX do:
# fields that do not fit the pattern raise ValueError. *_ reads items by index and unpacks none
# (an index past the fields raises IndexError), and a pattern of only wildcards reads no item
from typing import Any, NamedTuple


class Short(NamedTuple):
    x: int
    y: int
    z: int

    def __len__(self) -> int:
        return 2


class Long(NamedTuple):
    x: int

    def __len__(self) -> int:
        return 3


class Fits(NamedTuple):
    x: int
    y: int

    def __len__(self) -> int:
        return 2


class Empty(NamedTuple):
    x: int

    def __len__(self) -> int:
        return 0


class Plain(NamedTuple):
    x: int
    y: int


class Loud:
    def __eq__(self, other: object) -> bool:
        print("Loud.__eq__", other)
        return True


class K:
    A = Loud()


def two(v: Any) -> str:
    match v:
        case [a, b]:
            return f"two {a} {b}"
        case _:
            return "other"


def three(v: Any) -> str:
    match v:
        case [a, b, c]:
            return f"three {a} {b} {c}"
        case [*_]:
            return "any"
        case _:
            return "other"


def starred(v: Any) -> str:
    match v:
        case [a, *rest, b]:
            return f"star {a} {rest} {b}"
        case _:
            return "other"


def lazy(v: Any) -> str:
    match v:
        case [a, *_, b]:
            return f"lazy {a} {b}"
        case _:
            return "other"


def wild(v: Any) -> str:
    match v:
        case []:
            return "empty"
        case [_, _]:
            return "wild two"
        case [_, _, *_]:
            return "wild star"
        case _:
            return "other"


def named_rest(v: Any) -> str:
    match v:
        case [_, _, *rest]:
            return f"rest {rest}"
        case _:
            return "other"


def compared(v: Any, w: Any) -> str:
    match v:
        case [1, x] if x == w:
            return "compared"
        case _:
            return "other"


values: list[Any] = [Short(1, 2, 3), Long(7), Fits(4, 5), Empty(9), Plain(6, 8), [1, 2], (1, 2, 3), "ab"]
for f in [two, three, starred, lazy, wild, named_rest]:
    for v in values:
        try:
            print(f.__name__, repr(v), f(v))
        except (ValueError, IndexError) as e:
            print(f.__name__, repr(v), type(e).__name__, e)
for v in [Short(1, 2, 3), Fits(1, 2)]:
    try:
        print(compared(v, Loud()))
    except ValueError as e:
        print("ValueError:", e)
s: Any = Short(1, 2, 3)
try:
    match s:
        case [K.A, K.A]:
            print("matched")
except ValueError as e:
    print("ValueError before subpatterns:", e)
print(len(s), list(s), s[2])
