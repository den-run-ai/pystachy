# pystachy: dynamic-any
# An item of a bytearray held in Any read, stored and deleted by an index with __index__(), the
# index converted before the stored byte, with CPython's TypeError for an index or a byte that
# is not an int (#2121).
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


ba: Any = make(b"abcdef")
print(ba[Idx(1, "get")])
ba[0] = 65
ba[Idx(1, "set")] = Idx(66, "byte")
print(ba)
del ba[Idx(5, "del")]
print(ba)
for f in [lambda: ba["x"], lambda: ba[None], lambda: ba[1.5]]:
    try:
        print(f())
    except TypeError as e:
        print("TypeError", e)
try:
    ba["x"] = 1
except TypeError as e:
    print("TypeError", e)
try:
    ba[0] = "x"
except TypeError as e:
    print("TypeError", e)
try:
    ba[0] = 300
except ValueError as e:
    print("ValueError", e)
try:
    ba[99] = Idx(1, "value")
except IndexError as e:
    print("IndexError", e)
try:
    del ba[None]
except TypeError as e:
    print("TypeError", e)
print(ba)
