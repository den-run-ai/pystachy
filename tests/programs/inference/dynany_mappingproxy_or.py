# pystachy: dynamic-any
# | of a mapping proxy and an Any value is CPython's: the proxies' dicts merged into a new dict,
# in either operand order, and TypeError for a value that is no mapping; |= raises TypeError.
# The proxy's dict here is typed, and a program with one still runs | of other Any values (#1945).
# A typed dict's | with a dict, a proxy or a value that is no mapping held as an Any value is
# CPython's too.
from types import MappingProxyType
from typing import Any


def show(f: Any) -> None:
    try:
        print(f())
    except TypeError as e:
        print("TypeError", e)


d: dict[str, int] = {"a": 1, "b": 2}
m: Any = MappingProxyType(d)
x: Any = {"b": 3, "c": 4}
y: Any = 5
p: Any = MappingProxyType({"z": 9})
k: Any = {1: "one"}
print(y | 3, y & 6, x | {"d": 5})
show(lambda: m | x)
show(lambda: x | m)
show(lambda: m | p)
show(lambda: p | m)
show(lambda: m | {"q": 0})
show(lambda: m | k)
show(lambda: m | y)
show(lambda: y | m)
try:
    m |= x
except TypeError as e:
    print("TypeError", e)
print(d)
show(lambda: d | x)
show(lambda: x | d)
show(lambda: d | p)
show(lambda: p | d)
show(lambda: d | k)
show(lambda: d | y)
show(lambda: y | d)
n: Any = None
show(lambda: d | n)
s: Any = "s"
show(lambda: s | d)
xs: Any = [1]
show(lambda: d | xs)
r = d | x
r["e"] = 6
print(r, d, x)
