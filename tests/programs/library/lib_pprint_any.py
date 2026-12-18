# pystachy: dynamic-any
# pprint of Any values: each is written by its box's type, as CPython writes it, also where it
# is wrapped across lines (a dict, a list, a tuple, a set and a str), at a depth and compact.
import pprint
from typing import Any

x: Any = {"b": [1, "two"]}
print(pprint.pformat(x))
values: list[Any] = [
    {"key%d" % i: list(range(i)) for i in range(8)},
    [("a" * 30, i, {"z": [i] * 5}) for i in range(4)],
    (1, "x" * 90, None, 2.5, True),
    "word " * 30,
    {1, 2, 3},
    [[1, 2, [3, 4, [5, 6, ["deep" * 10]]]]],
    None,
    {(1, 2): "t", (0, 5): "u"},
]
for v in values:
    print(pprint.pformat(v, width=20, indent=2))
    print(pprint.pformat(v, compact=True, width=30))
    print(pprint.pformat(v, depth=2))
    print(pprint.pformat(v, sort_dicts=False, width=40))
pprint.pprint(values[0])
print(pprint.saferepr(values[3]), pprint.isreadable(values[2]), pprint.isrecursive(values[1]))
