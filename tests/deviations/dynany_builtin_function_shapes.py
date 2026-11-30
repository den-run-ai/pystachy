# Documented deviation (docs/dynamic-any.md): a builtin function held in an Any value is called as
# typed code calls it; a call that typed code does not compile for the builtin (a wrong number of
# arguments here, or a math function of an Any value) raises TypeError naming that limitation,
# where CPython raises its own binding TypeError or, for math.sqrt(16.0), returns 4.0.
# pystachy: dynamic-any
import math
from typing import Any

f: Any = len
sq: Any = math.sqrt
for call in [lambda: f(1, 2), lambda: sq(16.0)]:
    try:
        print(call())
    except TypeError as error:
        print("TypeError", error)
