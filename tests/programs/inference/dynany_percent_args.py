# pystachy: dynamic-any
# A literal format's number conversions of Any values format them as CPython does: an int, bool
# or float, an object by int(), __index__() or float(), else CPython's TypeError. An Any right
# operand is a tuple's items, a mapping's keys or one argument, as the run time finds it.
from typing import Any


class I:
    def __int__(self) -> int:
        return 7


class X:
    def __index__(self) -> int:
        return 255


class F:
    def __float__(self) -> float:
        return 1.25


n: Any = 42
f: Any = 2.5
b: Any = True
s: Any = "txt"
print("%d items" % n, "%5.1f|%-6d|%x|%o|%e|%+d" % (f, n, n, n, f, n))
print("%s=%.1f" % (s, f), "%d%%" % b, "%c%c" % (65, "z"), "%#X|%05.1f" % (n, f))
t: Any = (1, "two", 3.0)
d: Any = {"k": 7, "name": "v"}
print("%s, %s and %s" % t, "%(name)s=%(k)03d" % d, "%d" % (n,))
for v in [I(), X(), F(), None, [1]]:
    held: Any = v
    for c in ["%d", "%x", "%.2f"]:
        try:
            print(c % held)
        except TypeError as error:
            print("TypeError", error)
for bad in [lambda: "%d" % s, lambda: "%x" % f, lambda: "%d %d" % t, lambda: "%s" % t, lambda: "%(miss)s" % d]:
    try:
        print(bad())
    except (TypeError, KeyError) as error:
        print(type(error).__name__, error)
