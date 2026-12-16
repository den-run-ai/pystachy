# pystachy: dynamic-any
# An absent boxed None must leave every item in place (#2052).
from typing import Any

xs: list[str | tuple[str, str]] = ["x", ("x", "y"), "x"]
d: dict[str, str | tuple[str, str]] = {"a": "x", "b": ("x", "y")}
miss: Any = None
print(miss in xs, xs.count(miss), miss in d.values())
try:
    xs.index(miss)
except ValueError:
    print("no index")
try:
    xs.remove(miss)
except ValueError:
    print("miss", xs)
hit: Any = ("x", "y")
print(hit in xs, xs.count(hit), xs.index(hit), hit in d.values())
xs.remove(hit)
print(xs)
