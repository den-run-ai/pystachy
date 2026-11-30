# Documented deviation (docs/dynamic-any.md): a builtin function held in an Any value is called as
# typed code calls it; a call that typed code does not compile for the builtin (a wrong number of
# arguments here, or math.floor() of an Any value) raises TypeError naming that limitation,
# where CPython raises its own binding TypeError or, for math.floor(2.5), returns 2.
# pystachy: dynamic-any
import math
from typing import Any

f: Any = len
fl: Any = math.floor
for call in [lambda: f(1, 2), lambda: fl(2.5)]:
    try:
        print(call())
    except TypeError as error:
        print("TypeError", error)
