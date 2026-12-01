# pystachy: dynamic-any
"""len(), items, membership, slices and list methods of containers held in Any, which moved to
runtime.py. Inputs are built before timing."""
import sys
from time import perf_counter
from typing import Any


def index_list(n: int, o: Any) -> int:
    # o[i] of an Any list of boxes
    total = 0
    for i in range(n):
        total += o[i & 255]
    return total


def index_native(n: int, o: Any) -> int:
    # o[i] of a list[int] held in Any: its item's box from the identity companion
    total = 0
    for i in range(n):
        total += o[i & 255]
    return total


def store_list(n: int, o: Any) -> int:
    # o[i] = v of an Any list
    for i in range(n):
        o[i & 255] = i & 1023
    return o[17] + o[255]


def contains_tuple(n: int, t: Any, probes: list[Any]) -> int:
    # k in t of an Any tuple of 16 ints and strs: each item compared
    total = 0
    for i in range(n):
        if probes[i & 31] in t:
            total += 1
    return total


def contains_dict(n: int, d: Any, probes: list[Any]) -> int:
    # k in d, then d[k], of an Any dict
    total = 0
    for i in range(n):
        k = probes[i & 31]
        if k in d:
            total += d[k]
    return total


def lengths(n: int, xs: list[Any]) -> int:
    # len() of Any lists, dicts, tuples and strs
    total = 0
    for i in range(n):
        total += len(xs[i & 7])
    return total


def slices(n: int, o: Any, s: Any) -> int:
    # o[a:b] and s[a:b] of an Any list and str
    total = 0
    for i in range(n):
        a = i & 7
        total += len(o[a:a + 8]) + len(s[a:a + 4])
    return total


def append_pop(n: int, o: Any) -> int:
    # o.append(x) then o.pop() of an Any list
    total = 0
    for i in range(n):
        o.append(i)
        total += o.pop()
    return total & 1048575


kind = sys.argv[1]
n = int(sys.argv[2])
boxes: list[Any] = []
for i in range(256):
    boxes.append(i * 3)
held: Any = boxes
native: list[int] = []
for i in range(256):
    native.append(i * 5)
held_native: Any = native
store: list[Any] = [0] * 256
held_store: Any = store
items: list[Any] = []
for i in range(16):
    items.append(i if i % 2 == 0 else "t" + str(i))
held_tuple: Any = tuple(items)
probes: list[Any] = []
for i in range(32):
    probes.append(i if i % 2 == 0 else "t" + str(i % 20))
table: dict[Any, Any] = {}
for i in range(64):
    table[i if i % 2 == 0 else "t" + str(i)] = i
held_dict: Any = table
sized: list[Any] = [boxes, table, held_tuple, "abc", native, {1: 2}, (), "x" * 40]
text: Any = "abcdefghijklmnop"
start = perf_counter()
if kind == "dyn-index":
    result = index_list(n, held)
elif kind == "dyn-index-native":
    result = index_native(n, held_native)
elif kind == "dyn-store":
    result = store_list(n, held_store)
elif kind == "dyn-in-tuple":
    result = contains_tuple(n, held_tuple, probes)
elif kind == "dyn-in-dict":
    result = contains_dict(n, held_dict, probes)
elif kind == "dyn-len":
    result = lengths(n, sized)
elif kind == "dyn-slice":
    result = slices(n, held, text)
elif kind == "dyn-append-pop":
    result = append_pop(n, held)
else:
    raise ValueError("unknown workload")
elapsed = perf_counter() - start
print(result, elapsed)
