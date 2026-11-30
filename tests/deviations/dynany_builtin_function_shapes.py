# Documented deviation (docs/dynamic-any.md): a builtin function held in an Any value is called as
# typed code calls it; a call that typed code does not compile for the builtin (a wrong number of
# arguments here, or math.fsum() of a list of Any values) raises TypeError naming that limitation,
# where CPython raises its own binding TypeError or, for math.fsum([1.5, 2]), returns 3.5.
# pystachy: dynamic-any
import math
from typing import Any

f: Any = len
fs: Any = math.fsum
for call in [lambda: f(1, 2), lambda: fs([1.5, 2])]:
    try:
        print(call())
    except TypeError as error:
        print("TypeError", error)
