# pystachy: dynamic-any
from typing import Any

def scale(xs: list[Any], k: Any) -> list[Any]:
    return [x * k for x in xs]


vals: list[Any] = [1, 2.5, True, -3]
print(scale(vals, 2), scale(vals, 0.5), sum(vals), min(vals), max(vals), sorted(vals))
print([v // 2 for v in vals], [v % 2 for v in vals], [round(v) for v in vals], [abs(v) for v in vals])
print([str(v) for v in vals], [repr(v) for v in vals], [float(v) for v in vals], [int(v) for v in vals])
