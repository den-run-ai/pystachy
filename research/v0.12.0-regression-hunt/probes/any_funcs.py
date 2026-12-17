# pystachy: dynamic-any
from typing import Any

def apply(f: Any, *args: Any) -> Any:
    return f(*args)
def add(a: int, b: int) -> int:
    return a + b
print(apply(add, 1, 2), apply(len, [1, 2, 3]), apply(lambda x: x * 2, "ab"), apply(max, 3, 9, 4))
print(apply(sorted, [3, 1, 2]), apply(str.upper, "q"), apply(dict, a=1))
fs: Any = [abs, str, repr]
print([f(-1) for f in fs])
