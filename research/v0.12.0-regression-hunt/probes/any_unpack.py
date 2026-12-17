# pystachy: dynamic-any
from typing import Any

t: Any = (1, (2, 3), [4, 5])
a, (b, c), [d, e] = t
print(a, b, c, d, e)
first, *rest = t
print(first, rest)
def f(*a: Any, **k: Any) -> Any:
    return a, k
print(f(*[1, 2], **{"x": 3}))
