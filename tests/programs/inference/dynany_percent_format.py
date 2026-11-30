# pystachy: dynamic-any
# A format that only the run time knows, held in Any or in a typed str with an Any right operand,
# formats as CPython's str.__mod__ does, with * widths, %= and CPython's errors.
from typing import Any


def g(fs: str, a: Any) -> str:
    return fs % a


fmt: Any = "%s-%s"
print(fmt % (1, "x"), fmt % ("a", None))
one: Any = "<%r>"
print(one % "q", one % [1, 2], one % (3,))
star: Any = "%*d|%-*.*f|"
print(star % (5, 7, 8, 2, 3.14159))
print(g("%s/%d", ("x", 3)), g("%05.2f", 3.14159), g("%(a)s", {"a": 1}))
acc: Any = "%s+"
value: Any = 1
acc %= value
print(acc)
for bad in [lambda: fmt % (1,), lambda: fmt % (1, 2, 3), lambda: fmt % 1, lambda: g("%q", 1), lambda: g("%", 1)]:
    try:
        print(bad())
    except (TypeError, ValueError) as error:
        print(type(error).__name__, error)
