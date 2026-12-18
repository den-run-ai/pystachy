# pystachy: dynamic-any
# A typed list assigned to a slice of a bytearray held in Any is read one item at a time, each
# converted by its __index__() and checked before the next is read, as CPython reads it: a call
# that empties the list stops the copy, and a byte out of range raises before the next call.
from typing import Any


class I:
    def __init__(self, n: int, owner: list["I"], cut: bool) -> None:
        self.n = n
        self.owner = owner
        self.cut = cut

    def __index__(self) -> int:
        print("index", self.n)
        if self.cut:
            self.owner.clear()
        return self.n


def make(s: bytes) -> Any:
    return bytearray(s)


items: list[I] = []
items.append(I(65, items, True))
items.append(I(66, items, False))
ba = make(b"xyz")
ba[:] = items
print(ba, len(items))

grow: list[I] = []
grow.append(I(67, grow, False))
ba2 = make(b"xyz")
ba2[1:2] = grow
print(ba2)

nums: list[int] = [70, 71]
ba3 = make(b"xyz")
ba3[:1] = nums
print(ba3)

anyl: list[Any] = [I(72, grow, False), 73]
ba4 = make(b"xyz")
ba4[:1] = anyl
print(ba4)

bad: list[I] = []
bad.append(I(300, bad, False))
bad.append(I(74, bad, False))
ba5 = make(b"xyz")
try:
    ba5[:] = bad
except ValueError as e:
    print("ValueError", e, ba5)
