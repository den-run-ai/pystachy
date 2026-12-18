# pystachy: dynamic-any
# A typed dict or set assigned to a slice of a bytearray held in Any is read item by item: an
# item's __index__() that adds to the dict or set raises CPython's RuntimeError at the next item,
# and the bytearray keeps its bytes (bytearray(v) in bytearray_ass_subscript).
from typing import Any


class DictKey:
    def __init__(self, d: dict[Any, int], v: int, grow: bool) -> None:
        self.d = d
        self.v = v
        self.grow = grow

    def __index__(self) -> int:
        print("DictKey.__index__", self.v)
        if self.grow:
            self.d[DictKey(self.d, 99, False)] = 0
        return self.v


class SetItem:
    def __init__(self, s: set[Any], v: int, grow: bool) -> None:
        self.s = s
        self.v = v
        self.grow = grow

    def __index__(self) -> int:
        print("SetItem.__index__", self.v)
        if self.grow:
            self.s.add(SetItem(self.s, 99, False))
        return self.v


def make(s: bytes) -> Any:
    return bytearray(s)


def run() -> None:
    ba = make(b"xyz")
    d: dict[Any, int] = {}
    d[DictKey(d, 65, True)] = 1
    d[DictKey(d, 66, False)] = 2
    try:
        ba[0:1] = d
        print("dict ok", ba)
    except RuntimeError as e:
        print("dict RuntimeError", e, ba, len(d))
    s: set[Any] = set()
    s.add(SetItem(s, 67, True))
    try:
        ba[0:1] = s
        print("set ok", ba)
    except RuntimeError as e:
        print("set RuntimeError", e, ba, len(s))
    quiet: dict[Any, int] = {}
    quiet[DictKey(quiet, 68, False)] = 1
    quiet[DictKey(quiet, 69, False)] = 2
    ba[0:1] = quiet
    print(ba)
    calm: set[Any] = set()
    calm.add(SetItem(calm, 70, False))
    ba[0:1] = calm
    print(ba)


run()
