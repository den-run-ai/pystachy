# pystachy: dynamic-any
from typing import Any

def norm(x: Any) -> str:
    if isinstance(x, str):
        return x.strip().lower()
    return str(x)


items: list[Any] = ["  Hi ", 3, "OK", 2.0, None, "a,b"]
print([norm(i) for i in items], ",".join(norm(i) for i in items))
s: Any = items[5]
print(s.split(","), s.upper(), s * 2, s + "!", s[1:], len(s), "b" in s, s.index("b"))
