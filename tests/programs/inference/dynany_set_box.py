# pystachy: dynamic-any
# A set or frozenset display, comprehension or constructor whose value flows into Any storage
# holds Any elements from the start (set[Any], frozenset[Any]) and is boxed without a copy: each
# view is the same set, and len, in, truth and iteration see one another's changes (#775).
from typing import Any

s: Any = {1, 2, 3}
d: Any = {"tags": {"b", "a"}}
c: Any = {v * 2 for v in range(4)}
e: Any = set()
f: Any = frozenset([3, 1, 2, 3])
g: Any = frozenset({5, 6})
h: Any = set(range(3))
z: Any = frozenset()
print(len(s), 2 in s, 9 in s, bool(s), bool(e), bool(z), len(z))
print(sorted(d["tags"]), c, e, f, g, h, z)
alias: Any = s
alias.add(4)
print(s, alias is s, id(alias) == id(s))
d["tags"].add("c")
print(sorted(d["tags"]), len(d["tags"]), "c" in d["tags"])
typed: set[Any] = s
typed.discard(1)
print(s, typed is s, len(alias))
e.add("x")
e.add(7)
print(len(e), "x" in e, 7 in e, "y" in e)
items: list[Any] = [{1}, frozenset({2})]
items[0].add(5)
print(items, items[0] is items[0])
for v in s:
    print(v)


def grow(x: Any) -> Any:
    x.add(len(x) * 10)
    return x


print(grow(s) is s, s)
