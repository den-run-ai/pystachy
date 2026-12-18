# pystachy: dynamic-any
# A value assigned to a slice of a bytearray held in Any is copied, and its items checked, before
# the bounds are converted again, as CPython's bytearray_ass_subscript copies it: a bound's
# second __index__() that changes the value, or the bytearray itself, does not change what is
# assigned, and a bad item fails before that second conversion (#2121, #2203 review).
from typing import Any


class Bound:
    def __init__(self, items: list[int], ba: bytearray, name: str) -> None:
        self.n = 0
        self.items = items
        self.ba = ba
        self.name = name

    def __index__(self) -> int:
        self.n += 1
        print("index", self.name, self.n)
        if self.n == 2:
            self.items[0] = 66
            self.ba.append(90)
        return 0


class AnyBound:
    def __init__(self, items: Any) -> None:
        self.n = 0
        self.items = items

    def __index__(self) -> int:
        self.n += 1
        print("any index", self.n)
        if self.n == 2:
            self.items[0] = 66
        return 0


def make(s: bytes) -> Any:
    return bytearray(s)


def typed_list() -> None:
    ba = make(b"xyz")
    items = [65]
    ba[Bound(items, bytearray(), "list"):1] = items
    print(ba, items)


def any_list() -> None:
    ba = make(b"xyz")
    items: Any = [65]
    ba[AnyBound(items):1] = items
    print(ba, items)


def itself() -> None:
    ba = make(b"xyz")
    ba[Bound([0], ba, "self"):1] = ba
    print(ba)


def bad_item() -> None:
    ba = make(b"xyz")
    items = [300]
    try:
        ba[Bound([0], bytearray(), "bad"):1] = items
    except ValueError as e:
        print("ValueError", e)
    print(ba)


typed_list()
any_list()
itself()
bad_item()
