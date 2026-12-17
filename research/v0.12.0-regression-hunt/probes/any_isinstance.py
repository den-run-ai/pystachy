# pystachy: dynamic-any
from typing import Any

vals: list[Any] = [1, 1.5, "s", b"b", [1], (1,), {1: 2}, {1}, None, True, 1 + 2j]
for v in vals:
    print(type(v).__name__, isinstance(v, int), isinstance(v, (str, bytes)), isinstance(v, (list, tuple)), bool(v))
