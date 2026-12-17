# pystachy: dynamic-any
from typing import Any

a: Any = {"x": 1, "y": 2}
b: Any = {"y": 3, "z": 4}
print(a | b, {**a, **b}, a.get("q", 0), a.pop("x"), a, list(b.keys()), b.popitem(), b)
c: Any = dict.fromkeys("ab", 0)
c.update({"a": 5}, b=6)
print(c, c == {"a": 5, "b": 6}, sorted(c.items(), key=lambda kv: -kv[1]))
