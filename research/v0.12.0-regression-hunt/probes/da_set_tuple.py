# pystachy: dynamic-any
from typing import Any

s: Any = {1, 2, 3}
s.add(2)
s.add(4)
t: Any = (1, "a", 2.5)
print(sorted(s), len(s), 3 in s, t[1], len(t), t + (None,), t * 2, t.index("a"), t.count(1))
a, b, c = t
print(a, b, c, list(t), set(t) == {1, "a", 2.5})
