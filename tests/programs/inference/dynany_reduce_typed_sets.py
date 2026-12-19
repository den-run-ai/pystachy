# pystachy: dynamic-any
# math.fsum() and math.prod() in a module that compiles Any statically (typedreduce), given a
# set or a dict of an opted-in caller's Any values: each item is taken through the container's
# own iterator as it comes, as in CPython, so an item's __float__() that changes the container's
# size raises CPython's RuntimeError. A frozenset's and a tuple's items are summed.
from typing import Any
import typedreduce


class Grows:
    def __init__(self, box: Any, tag: int) -> None:
        self.box = box
        self.tag = tag

    def __float__(self) -> float:
        print("float", self.tag)
        if isinstance(self.box, set):
            self.box.add(2.0)
        else:
            self.box[9.0] = 9
        return 1.0

    def __hash__(self) -> int:
        return self.tag

    def __eq__(self, other: object) -> bool:
        return self is other


s: set[Any] = set()
s.add(Grows(s, 1))
try:
    print(typedreduce.total(s))
except RuntimeError as e:
    print("RuntimeError", e)
print(len(s))

d: dict[Any, Any] = {}
d[Grows(d, 2)] = 1
d[4.0] = 2
try:
    print(typedreduce.total(d))
except RuntimeError as e:
    print("RuntimeError", e)
print(len(d))

plain: set[Any] = {1.5, 2.5}
print(typedreduce.total(plain), typedreduce.product(plain))
keys: dict[Any, Any] = {3.0: 1, 4.0: 2}
print(typedreduce.total(keys), typedreduce.product(keys))
fz: frozenset[Any] = frozenset([1.5, 2.5])
print(typedreduce.total(fz))
t: tuple[Any, ...] = (1.0, 2.0)
print(typedreduce.total(t), typedreduce.product(t))
