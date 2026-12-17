# pystachy: dynamic-any
from typing import Any

rows: list[Any] = [{"n": "b", "v": 2}, {"n": "a", "v": 2}, {"n": "c", "v": 1}]
print(sorted(rows, key=lambda r: (r["v"], r["n"])))
print(sorted(rows, key=lambda r: r["n"], reverse=True)[0], max(rows, key=lambda r: r["v"])["n"])
mixed: list[Any] = [3, 1.5, 2, True]
print(sorted(mixed), sum(mixed), min(mixed))
