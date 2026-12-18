# pystachy: dynamic-any
# An unhashable Any value looked up among a typed dict's or set's str keys, by in, not in, get(),
# [] and a keys() view, raises CPython's TypeError (unhashable type), as CPython hashes a key
# before it compares it; a str key is found as before (#2121).
from typing import Any

d: dict[str, int] = {"a": 1}
s: set[str] = {"a"}
for k in [[1], {"x": 1}, {3}, "a", "b"]:
    v: Any = k
    tests = [
        ("in", lambda: v in d),
        ("not in", lambda: v not in d),
        ("keys", lambda: v in d.keys()),
        ("get", lambda: d.get(v)),
        ("set", lambda: v in s),
        ("item", lambda: d[v]),
    ]
    for name, f in tests:
        try:
            print(name, f())
        except TypeError as e:
            print(name, "TypeError", e)
        except KeyError as e:
            print(name, "KeyError", e)
