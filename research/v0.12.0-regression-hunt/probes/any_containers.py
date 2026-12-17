# pystachy: dynamic-any
from typing import Any

d: Any = {"a": 1, "b": [1, 2, {"c": 3}]}
d["b"][2]["c"] += 10
d.setdefault("z", []).append(5)
print(d, len(d), sorted(d), list(d.items())[0])
l: Any = [3, 1, 2]
l.sort(); l.append("x"); l.insert(0, None)
print(l, l.index(2), l.count(1), l[1:3], l[::-1])
s: Any = {1, 2, 3}
s.add(4); s.discard(1)
print(sorted(s), 2 in s, len(s))
t: Any = (1, [2], "3")
print(t[1], t.index("3"), t + (4,), t * 2)
