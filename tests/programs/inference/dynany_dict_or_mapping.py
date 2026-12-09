# pystachy: dynamic-any
# | of a dict and an OrderedDict, Counter or defaultdict held as Any values, in both orders
# (#1982): each result's type and items as CPython's, the operands unchanged
from collections import Counter, OrderedDict, defaultdict
from typing import Any

z: Any = {"a": 1, "b": 0}
w: Any = OrderedDict({"b": 2})
c: Any = Counter({"b": 3, "c": 1})
dd0: defaultdict[str, int] = defaultdict(int)
dd0["b"] = 4
dd: Any = dd0
for x, y in [(z, w), (w, z), (z, c), (c, z), (z, dd), (dd, z)]:
    r = x | y
    print(type(x).__name__, type(y).__name__, type(r).__name__, r)
print(z, w, c, dd)
