# An OrderedDict holds its items in two dicts and looks a key up in both, and indexing a
# defaultdict tests the key before it reads it (lib/compatibility.md), so that a key's __hash__
# runs more often than with CPython's: twice for a lookup, and four times for each key that a
# copy reads and inserts. A defaultdict takes a dict whose types are not its own key by key, each
# hashed. CPython prints 1 for each lookup below, 2 for the OrderedDict made of two items, 2 for
# its copy and 0 for the update()
from collections import OrderedDict, defaultdict
from typing import Optional

calls: list[int] = [0]


class Key:
    def __init__(self, n: int) -> None:
        self.n = n

    def __hash__(self) -> int:
        calls[0] += 1
        return self.n

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Key) and other.n == self.n


d: dict[Key, int] = {Key(1): 1, Key(2): 2}
dd: defaultdict[Key, int] = defaultdict(int, d)
b = calls[0]
print("defaultdict[key]", dd[Key(1)], calls[0] - b)
dn: defaultdict[Key, Optional[int]] = defaultdict(lambda: None)
b = calls[0]
dn.update(d)
print("update(dict[Key, int])", len(dn), calls[0] - b)
b = calls[0]
od: OrderedDict[Key, int] = OrderedDict(d)
print("OrderedDict(d)", len(od), calls[0] - b)
b = calls[0]
c = od.copy()
print("copy()", len(c), calls[0] - b)
b = calls[0]
od[Key(3)] = 3
print("od[key] = value", len(od), calls[0] - b)
b = calls[0]
print("od[key]", od[Key(1)], calls[0] - b)
