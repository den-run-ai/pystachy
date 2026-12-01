# Documented deviation (docs/dynamic-any.md): a builtin function held in an Any value is called as
# typed code calls it; a call that typed code does not compile for the builtin (a wrong number of
# arguments here) raises TypeError naming that limitation, where CPython raises its own binding
# TypeError.
# pystachy: dynamic-any
from typing import Any

f: Any = len
for call in [lambda: f(1, 2)]:
    try:
        print(call())
    except TypeError as error:
        print("TypeError", error)
