# pystachy: dynamic-any
# A slice of a bytearray held in Any assigned and deleted, as CPython's bytearray_ass_subscript:
# another bytearray's bytes by the bounds as converted (the step's __index__() first), any other
# value (the bytearray itself too) copied first and the bounds converted again, a number or a
# str rejected, and an extended slice's length checked (#2121).
from typing import Any


class Idx:
    def __init__(self, n: int, tag: str) -> None:
        self.n = n
        self.tag = tag

    def __index__(self) -> int:
        print("index", self.tag)
        return self.n


def make(s: bytes) -> Any:
    return bytearray(s)


def items():
    print("items")
    yield 81
    yield 82


def assign(ba: Any) -> None:
    ba[1:3] = bytearray(b"XYZ")
    print(ba)
    ba[Idx(0, "lo"):Idx(1, "hi")] = make(b"Q")
    print(ba)
    ba[Idx(1, "lo"):Idx(3, "hi")] = items()
    print(ba)
    ba[Idx(4, "lo"):] = (x for x in [65, 66])
    print(ba)
    ba[::Idx(2, "st")] = b"wxy"
    print(ba)
    ba[0:1] = [49, 50]
    print(ba)
    ba[Idx(0, "lo"):Idx(1, "hi")] = ba
    print(ba)


def reject(ba: Any) -> None:
    try:
        ba[Idx(0, "lo"):Idx(1, "hi"):0] = b"q"
    except ValueError as e:
        print("ValueError", e)
    try:
        ba[::2] = b"q"
    except ValueError as e:
        print("ValueError", e)
    for v in [5, "ab", 2.5]:
        try:
            ba[0:2] = v
        except TypeError as e:
            print("TypeError", e)
    try:
        ba[0:1] = [300]
    except ValueError as e:
        print("ValueError", e)
    try:
        ba[0:1] = ["a"]
    except TypeError as e:
        print("TypeError", e)


def delete(ba: Any) -> None:
    del ba[Idx(0, "lo"):Idx(2, "hi")]
    print(ba)
    del ba[::2]
    print(ba)
    print(len(ba), ba)


def convert(ba: Any) -> None:
    w: list[str] = ["p"]
    try:
        ba[0:1] = w
    except TypeError as e:
        print("TypeError", e)
    for v in [[Idx(70, "item"), 71], [True, 300, "x"], ["x", 300]]:
        try:
            ba[0:1] = v
            print(ba)
        except (TypeError, ValueError) as e:
            print(type(e).__name__, e)


ba: Any = make(b"abcdef")
assign(ba)
reject(ba)
delete(ba)
convert(ba)
