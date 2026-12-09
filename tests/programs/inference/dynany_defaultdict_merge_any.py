# pystachy: dynamic-any
# An Any value on each path of a defaultdict's merges (#2002): a typed defaultdict's update(), |=,
# | and reflected | take an Any dict's items, and a defaultdict held as an Any value copies itself
# and merges Any dicts, each with CPython's items in its order
from collections import defaultdict
from typing import Any

z: Any = {"a": 1, "b": 2}
d: dict[str, int] = {"b": 20, "c": 30}

dd: defaultdict[str, int] = defaultdict(int, d)
print("|", dd | z)
print("reflected |", z | dd)
dd.update(z)
print("update()", dd)
e: defaultdict[str, int] = defaultdict(int)
e |= z
print("|=", e)

held: defaultdict[str, int] = defaultdict(int, d)
w: Any = held
print("Any copy()", w.copy())
v: Any = {"b": 20, "c": 30}
print("Any |", w | v, w | z)
print("Any reflected |", v | w, z | w)
w.update(z)
print("Any update()", w)
w |= v
print("Any |=", w, held is w)
print("missing", w["x"], e["x"], sorted(w), sorted(e))
