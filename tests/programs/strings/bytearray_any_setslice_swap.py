# pystachy: dynamic-any
# A typed dict or set assigned to a slice of a bytearray held in Any is read from itself as it
# changes, as CPython's iterators read it: an item's __index__() that replaces another key keeps
# the size, so the new key is read next; one that replaces itself leaves more keys than the dict
# had (RuntimeError: dictionary keys changed during iteration). A set[Any] is read by its box's
# iterator, a set[Elem2] as a typed set.
from typing import Any


class Key:
    def __init__(self, d: dict[Any, int], n: int, mode: str) -> None:
        self.d = d
        self.n = n
        self.mode = mode

    def __index__(self) -> int:
        print("Key.__index__", self.n)
        if self.mode == "other":
            for k in list(self.d):
                if k is not self:
                    del self.d[k]
                    break
            self.d[Key(self.d, 67, "")] = 0
        elif self.mode == "self":
            del self.d[self]
            self.d[Key(self.d, 68, "")] = 0
        return self.n

    def __hash__(self) -> int:
        return self.n

    def __eq__(self, o: object) -> bool:
        return isinstance(o, Key) and o.n == self.n


class Elem:
    def __init__(self, s: set[Any], n: int, swap: bool) -> None:
        self.s = s
        self.n = n
        self.swap = swap

    def __index__(self) -> int:
        print("Elem.__index__", self.n)
        if self.swap:
            for e in list(self.s):
                if e is not self:
                    self.s.discard(e)
                    break
            self.s.add(Elem(self.s, 3, False))
        return self.n

    def __hash__(self) -> int:
        return self.n

    def __eq__(self, o: object) -> bool:
        return isinstance(o, Elem) and o.n == self.n


class Elem2:
    def __init__(self, s: "set[Elem2]", n: int, swap: bool) -> None:
        self.s = s
        self.n = n
        self.swap = swap

    def __index__(self) -> int:
        print("Elem2.__index__", self.n)
        if self.swap:
            for e in list(self.s):
                if e is not self:
                    self.s.discard(e)
                    break
            self.s.add(Elem2(self.s, 3, False))
        return self.n

    def __hash__(self) -> int:
        return self.n

    def __eq__(self, o: object) -> bool:
        return isinstance(o, Elem2) and o.n == self.n


def make(s: bytes) -> Any:
    return bytearray(s)


def fill(mode: str) -> None:
    ba = make(b"xyz")
    d: dict[Any, int] = {}
    d[Key(d, 65, mode)] = 0
    d[Key(d, 66, "")] = 0
    try:
        ba[0:2] = d
        print(mode, ba, len(d))
    except RuntimeError as e:
        print(mode, "RuntimeError", e, ba, len(d))


fill("")
fill("other")
fill("self")
ba = make(b"xyz")
s: set[Any] = set()
s.add(Elem(s, 1, True))
s.add(Elem(s, 2, False))
ba[0:2] = s
print(ba, len(s))
typed: set[Elem2] = set()
typed.add(Elem2(typed, 1, True))
typed.add(Elem2(typed, 2, False))
ba[0:2] = typed
print(ba, len(typed))
