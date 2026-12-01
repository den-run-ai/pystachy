# pystachy: dynamic-any
# iter() of an Any str is CPython's str_ascii_iterator where the str is ASCII (an empty one too),
# and str_iterator where it is not; reversed() of either is reversed
from typing import Any

for s in ["", "abc", "hé", "€uro", "\U0001d11e"]:
    x: Any = s
    it = iter(x)
    print(type(it).__name__, list(it), type(reversed(x)).__name__)
