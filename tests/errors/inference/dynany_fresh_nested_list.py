# error: a list[list[str]] cannot become an Any value: its items are typed, and Any's containers hold Any items (make it a list[Any] from the start, or copy it)
# pystachy: dynamic-any
# A new list of lists holds the same inner lists as its source: boxing it would copy them
from typing import Any

rows = [["a"], ["b"]]
e: Any = list(rows)
e[0].append("c")
print(rows)
