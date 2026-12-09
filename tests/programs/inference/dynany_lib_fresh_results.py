# pystachy: dynamic-any
# keys(), values(), items() and copy() of lib's containers held as Any values, and a Counter's
# most_common(): each makes a new list or dict, which becomes an Any value of the boxes of its
# items, as a builtin's fresh result does. Views print as lists here (dict views are snapshots:
# docs/language/compatibility.md), so the lists are printed. Changing a result changes no source.
from collections import Counter, OrderedDict, defaultdict
from types import MappingProxyType
from typing import Any

d: dict[str, int] = {"a": 1, "b": 2}
m: Any = MappingProxyType(d)
print(list(m.keys()), list(m.values()), list(m.items()), m.copy())
c: Any = Counter("abca")
print(sorted(c.keys()), sorted(c.items()), c.most_common(1), c.most_common(0), c.most_common())
o: Any = OrderedDict([("x", 1), ("y", 2)])
o.move_to_end("x")
print(list(o.keys()), list(o.items()), list(o.values()))
dd: Any = defaultdict[str, int](int)
dd["z"] += 3
print(list(dd.keys()), list(dd.items()), list(dd.values()))

# (the results are new: setting an item of a copy or appending to a list changes no source)
cp: Any = m.copy()
cp["c"] = 3
print(cp, dict(d), len(m))
mc: Any = c.most_common(1)
mc.append(("z", 9))
print(mc, c.most_common(1))

# (items of Any values, the dict's own: appending to one changes the dict; and other Any values'
# keys() and items() beside the boxed containers)
da: dict[Any, Any] = {"k": [1]}
n: Any = MappingProxyType(da)
x: Any = {"b": 2}
print(list(n.items()), list(n.keys()), list(x.items()), list(x.keys()))
print(list(n.items())[0][1] is da["k"], list(n.values())[0] is da["k"])
v: Any = list(n.values())[0]
v.append(2)
print(da, list(n.items())[0][1] is v)
