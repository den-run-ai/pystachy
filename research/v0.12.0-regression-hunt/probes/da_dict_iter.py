# pystachy: dynamic-any
from typing import Any

d: Any = {"b": 2, "a": 1.5, "c": "x"}
for k in d:
    print(k, d[k])
for k, v in sorted(d.items()):
    print(k, type(v).__name__)
print(list(d.keys()), list(d.values()), d.get("z", 0), "a" in d, len(d))
del d["b"]
d.update({"e": [1]})
print(d, d.pop("a"), d)
