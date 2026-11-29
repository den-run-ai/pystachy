"""Keys that a type descriptor describes, whose hashes, comparison and probes moved to runtime.py. Inputs are built before timing."""
import sys
from time import perf_counter


class Point:
    # a key whose class defines __hash__ and __eq__: hashed and compared by them
    def __init__(self, x: int, y: int) -> None:
        self.x = x
        self.y = y

    def __hash__(self) -> int:
        return self.x * 31 + self.y

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Point) and self.x == other.x and self.y == other.y


def hash_tuples(n: int, ts: list[tuple[int, int, int]]) -> int:
    # hash() of a tuple of ints: CPython's tuplehash over its items' hashes
    total = 0
    for i in range(n):
        total ^= hash(ts[i & 255])
    return total & 1023


def str_pairs(n: int) -> int:
    # a dict of (int, str) keys: an item of each kind compared in place
    total = 0
    words = ["a", "bb", "ccc", "dddd"]
    d: dict[tuple[int, str], int] = {}
    for i in range(n):
        k = (i & 63, words[i & 3])
        if k in d:
            total += d[k]
        else:
            d[k] = i & 15
    return total + len(d)


def nested_keys(n: int) -> int:
    # a set of tuples that hold a tuple: hashed by their items' hashes, compared item by item
    total = 0
    s: set[tuple[int, tuple[int, int]]] = set()
    for i in range(n):
        k = (i & 31, (i & 7, (i >> 3) & 3))
        if k in s:
            total += 1
        else:
            s.add(k)
    return total + len(s)


def object_keys(n: int, ps: list[Point]) -> int:
    # a dict of objects whose class defines __hash__ and __eq__: the program's methods
    total = 0
    d: dict[Point, int] = {}
    for i in range(n):
        p = ps[i & 127]
        if p in d:
            total += d[p]
        else:
            d[p] = i & 7
    return total + len(d)


def float_set(n: int, fs: list[float]) -> int:
    # a set of floats: CPython's hash of a float
    total = 0
    s: set[float] = set()
    for i in range(n):
        x = fs[i & 511]
        if x in s:
            total += 1
        else:
            s.add(x)
        if (i & 4095) == 4095:
            s.clear()
    return total + len(s)


kind = sys.argv[1]
n = int(sys.argv[2])
triples = [(i, i * 7, i * 13) for i in range(256)]
points = [Point(i & 15, i >> 4) for i in range(128)]
floats = [i / 8 for i in range(512)]
start = perf_counter()
if kind == "key-hash-tuples":
    result = hash_tuples(n, triples)
elif kind == "key-str-pairs":
    result = str_pairs(n)
elif kind == "key-nested":
    result = nested_keys(n)
elif kind == "key-objects":
    result = object_keys(n, points)
elif kind == "key-float-set":
    result = float_set(n, floats)
else:
    raise ValueError("unknown workload")
elapsed = perf_counter() - start
print(result, elapsed)
