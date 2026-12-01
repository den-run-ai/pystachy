# error: a nested sequence or class pattern in a pattern of an Any subject is not supported: it may be a list, whose items CPython takes before matching any; capture the item and match it in a nested match, or use *_
# pystachy: dynamic-any
from typing import Any

v: Any = [1, [2, 3]]
match v:
    case [1, [a, b]]:
        print(a, b)
