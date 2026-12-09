# pystachy: dynamic-any
# A store into a dict of ints or floats keeps the number, not its object (#1986): the name stored
# keeps its own object, and an index that rebinds it does not change what was stored. A dict of
# Any values keeps the object read before the index runs, as CPython's does.
from collections import Counter
from typing import Any

orig: Any = int("5000")
other: Any = int("6000")
v = int("5000")


def rebind() -> int:
    global v
    v = 7
    return 1


def put(d: dict[int, int], k: int, x: int) -> Any:
    d[k] = x
    held: Any = x
    return held


numbers: dict[int, int] = {}
print("binding", put(numbers, 1, orig) is orig, numbers)
values: dict[int, Any] = {}
held: Any = v
numbers[rebind()] = v
print("numbers after rebind", numbers, v)
v = int("5000")
held = v
values[rebind()] = v
print("values after rebind", values[1] is held, v)
fl: Any = float("2.5")
floats: dict[str, float] = {}
floats["x"] = fl
print("floats", floats)
counts: Counter[int] = Counter()
for i in range(10):
    counts[i % 3] += 1
print("counter", counts[0], counts[1], counts[2])
