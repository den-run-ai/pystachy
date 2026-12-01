# pystachy: dynamic-any
# A builtin function is an Any value: called with Any arguments as typed code calls it, keywords
# included, with its own errors, the same object at each read, and CPython's names and type.
import math
from typing import Any


ops: dict[str, Any] = {"len": len, "sum": sum, "max": max, "sorted": sorted, "abs": abs, "repr": repr}
xs: Any = [3, 1, 2]
print(ops["len"](xs), ops["sum"](xs), ops["max"](xs), ops["sorted"](xs), ops["abs"](-4), ops["repr"]("a"))
print(ops["max"](4, 9, 2), ops["sorted"](xs, reverse=True), ops["sum"](xs, 10))
f: Any = len
g: Any = len
sq: Any = math.sqrt
print(f == g, f is g, f != ops["sum"], callable(f), type(f).__name__)
print(f.__name__, f.__qualname__, f.__module__, sq.__name__, sq.__module__)
p: Any = print
p("x", "y", sep="-")
try:
    f(5)
except TypeError as error:
    print("TypeError", error)
