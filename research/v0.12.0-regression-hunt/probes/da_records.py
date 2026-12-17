# pystachy: dynamic-any
from typing import Any

rows: list[Any] = [{"n": "a", "v": 3}, {"n": "b", "v": 1.5}, {"n": "c", "v": -2}]
rows.sort(key=lambda r: r["v"])
print([r["n"] for r in rows], sum(r["v"] for r in rows), max(rows, key=lambda r: r["v"])["n"])
by = {r["n"]: r for r in rows}
by["a"]["v"] = 10
print(rows[-1], by["a"] is rows[-1], [type(r["v"]).__name__ for r in rows])
