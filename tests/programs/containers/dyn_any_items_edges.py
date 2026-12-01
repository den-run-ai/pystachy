# pystachy: dynamic-any
# pystachy: python-int
# len(), items, membership, slices and list methods of Any values at their edges: a wide or
# bool index, a native list[int] held in Any, a dict's slice key, an __eq__ that changes the
# list it is searched in, and update()'s pairs
from typing import Any


def show(f: Any, *args: Any) -> None:
    try:
        print(f(*args))
    except (IndexError, KeyError, TypeError, ValueError, OverflowError) as error:
        print(type(error).__name__, error)


def item(o: Any, k: Any) -> Any:
    return o[k]


def length(o: Any) -> Any:
    return len(o)


def has(o: Any, k: Any) -> Any:
    return k in o


def piece(o: Any, lo: Any, hi: Any, st: Any) -> Any:
    return o[lo:hi:st]


values: Any = [10, 20, 30]
pair: Any = (1, "b")
text: Any = "héllo"
table: Any = {1: "one", "k": 2}
containers: list[Any] = [values, pair, text, table, 5, None]
for o in containers:
    show(length, o)
keys: list[Any] = [0, -1, 3, -4, True, False, 2 ** 70, -(2 ** 70), "0", 1.0, None]
for k in keys:
    show(item, values, k)
    show(item, pair, k)
    show(item, text, k)
show(item, table, 1)
show(item, table, "missing")
show(item, 5, 0)

# a dict's slice is a key it never holds, hashed first: an unhashable bound's TypeError comes first
show(piece, table, 1, 2, None)
show(piece, table, None, None, None)
show(piece, table, [1], 2, None)
bounds: list[Any] = [None, 1, -2, 2 ** 70, -(2 ** 70), True]
steps: list[Any] = [None, 1, 2, -1, -(2 ** 70)]
for lo in bounds:
    for st in steps:
        show(piece, values, lo, None, st)
        show(piece, text, lo, None, st)
        show(piece, pair, None, lo, st)
show(piece, values, None, None, 0)
show(piece, values, "a", None, None)
show(piece, 5, None, None, None)

# membership: an __eq__ that empties the list it is searched in stops the search
class Drain:
    def __init__(self, target: list[Any]) -> None:
        self.target = target

    def __eq__(self, other: Any) -> bool:
        print("drain", other)
        self.target.clear()
        return False


boxes: list[Any] = [1, 2, 3, 4]
drain: Any = Drain(boxes)
held: Any = boxes
print(drain in held, boxes)
show(has, text, "é")
show(has, text, 1)
show(has, pair, "b")
show(has, table, "k")
show(has, iter([1, 2, 3]), 2)
show(has, 5, 1)

# a native list[int] held in Any: its stores take ints alone, and a copy or slice of it is a
# list of boxes that takes anything
native: list[int] = [1, 2, 3, 4, 5]
alias: Any = native
alias.append(6)
alias.insert(-1, 7)
print(alias.pop(), alias.pop(0), native)
copy = alias.copy()
copy.append("x")
print(copy, native)
part = alias[::2]
part.append(None)
print(part, native)
try:
    alias[::2] = [9]
except ValueError as error:
    print(error)
alias[::2] = [8, 8, 8]
alias[1:3] = [0]
print(native, alias.index(8, -2), alias.count(8))
try:
    alias.index(8, 2 ** 70)
except ValueError as error:
    print(error)
del alias[0]
del alias[::2]
print(native)
show(item, alias, -1)

# update() of an Any dict's pairs: a list, a tuple and an iterator of two, then a wrong length
target: Any = {}
target.update([[1, 2], (3, 4), iter("ab")])
print(target)
wrong: list[Any] = [[[1, 2, 3]], [5], [(1,)]]
for bad in wrong:
    try:
        target.update(bad)
    except (TypeError, ValueError) as error:
        print(type(error).__name__, error)
print(target)
