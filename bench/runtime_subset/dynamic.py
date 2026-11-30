# pystachy: dynamic-any
"""Any's ==, ordering, hashes and truth, which moved to runtime.py. Inputs are built before timing."""
import sys
from time import perf_counter
from typing import Any


class Point:
    # an object whose class defines __eq__ and __hash__: compared by them through Any
    def __init__(self, x: int, y: int) -> None:
        self.x = x
        self.y = y

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Point) and self.x == other.x and self.y == other.y

    def __hash__(self) -> int:
        return self.x * 31 + self.y


def eq_mixed(n: int, xs: list[Any]) -> int:
    # == of Any values of ints, floats and strs: by kind, an int and a float across kinds
    total = 0
    for i in range(n):
        if xs[i & 255] == xs[(i * 7) & 255]:
            total += 1
    return total


def order_numbers(n: int, xs: list[Any]) -> int:
    # < of Any numbers, ints and floats
    total = 0
    for i in range(n):
        if xs[i & 255] < xs[(i * 7) & 255]:
            total += 1
    return total


def dict_keys(n: int, keys: list[Any]) -> int:
    # in, then a read or a store, in a dict of Any keys, ints and strs: their hashes and the probes'
    # comparisons
    d: dict[Any, int] = {}
    total = 0
    for i in range(n):
        k = keys[i & 255]
        if k in d:
            total += d[k]
        else:
            d[k] = i & 15
    return total + len(d)


def hash_values(n: int, keys: list[Any]) -> int:
    # hash() of Any values: ints, bools, floats and tuples of ints (a str's hash is not CPython's)
    total = 0
    for i in range(n):
        total = (total + hash(keys[i & 255])) & 1048575  # (a sum: an xor of each value an even number of times is 0)
    return total


def in_list(n: int, hay: list[Any], probes: list[Any]) -> int:
    # in of a list[Any] of 32 values: each item compared, identity first
    total = 0
    for i in range(n):
        if probes[i & 63] in hay:
            total += 1
    return total


def truth(n: int, xs: list[Any]) -> int:
    # bool() of Any values of every builtin kind
    total = 0
    for i in range(n):
        if xs[i & 255]:
            total += 1
    return total


def eq_objects(n: int, ps: list[Any]) -> int:
    # == of Any values that are objects whose class defines __eq__: the program's method
    total = 0
    for i in range(n):
        if ps[i & 127] == ps[(i * 5) & 127]:
            total += 1
    return total


def sort_mixed(n: int, xs: list[Any]) -> int:
    # sorted() of 256 Any numbers, ints and floats: each comparison an Any ordering
    total = 0
    for i in range(n):
        ys = sorted(xs)
        total += 1 if ys[i & 255] == ys[255 - (i & 255)] else 0
    return total


kind = sys.argv[1]
n = int(sys.argv[2])
mixed: list[Any] = []
for i in range(256):
    mixed.append(i % 17 if i % 3 == 0 else (i % 17) * 1.0 if i % 3 == 1 else "s" + str(i % 17))
numbers: list[Any] = []
for i in range(256):
    numbers.append((i * 37) % 101 if i % 2 == 0 else ((i * 37) % 101) / 2)
keys: list[Any] = []
for i in range(256):
    keys.append(i % 97 if i % 2 == 0 else "k" + str(i % 89))
hashed: list[Any] = []
for i in range(256):
    hashed.append(i if i % 4 == 0 else i % 2 == 1 if i % 4 == 1 else i / 7 if i % 4 == 2 else (i, i * 3))
hay: list[Any] = []
for i in range(32):
    hay.append(i * 3 if i % 2 == 0 else "w" + str(i))
probes: list[Any] = []
for i in range(64):
    probes.append(i if i % 2 == 0 else "w" + str(i % 40))
values: list[Any] = []
for i in range(256):
    j = i % 8
    values.append(None if j == 0 else i % 3 if j == 1 else (i % 3) * 0.5 if j == 2 else "x" * (i % 2) if j == 3
                  else [1] * (i % 2) if j == 4 else {i: i} if i % 2 == 0 and j == 5 else (i,) if j == 6 else True)
points: list[Any] = []
for i in range(128):
    points.append(Point(i & 7, i >> 5))
start = perf_counter()
if kind == "dyn-eq-mixed":
    result = eq_mixed(n, mixed)
elif kind == "dyn-order":
    result = order_numbers(n, numbers)
elif kind == "dyn-dict-keys":
    result = dict_keys(n, keys)
elif kind == "dyn-hash":
    result = hash_values(n, hashed)
elif kind == "dyn-in-list":
    result = in_list(n, hay, probes)
elif kind == "dyn-truth":
    result = truth(n, values)
elif kind == "dyn-eq-objects":
    result = eq_objects(n, points)
elif kind == "dyn-sort":
    result = sort_mixed(n, numbers)
else:
    raise ValueError("unknown workload")
elapsed = perf_counter() - start
print(result, elapsed)
