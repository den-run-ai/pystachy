"""Counted tuples, the byte scan of json's strings and the count of a str's code points, which
moved to runtime.py. Inputs are built before timing."""
import sys
from time import perf_counter
import json


def items(n: int, t: tuple[int, ...]) -> int:
    # t[i] of a tuple of 64 ints
    total = 0
    for i in range(n):
        total += t[i & 63]
    return total


def slices(n: int, t: tuple[int, ...]) -> int:
    # t[a:a + 8]
    total = 0
    for i in range(n):
        a = i & 31
        total += len(t[a:a + 8])
    return total


def concats(n: int, a: tuple[int, ...], b: tuple[int, ...]) -> int:
    # a + b of two tuples of 4
    total = 0
    for _ in range(n):
        total += len(a + b)
    return total


def of_lists(n: int, xs: list[int]) -> int:
    # tuple(xs) of a list of 16 ints, and t.index() of its last
    total = 0
    for _ in range(n):
        t = tuple(xs)
        total += t.index(xs[15])
    return total


def scans(n: int, doc: str) -> int:
    # json.loads() of a str of 4 KiB, which its parser scans for a quote, a backslash or a
    # control byte a word at a time
    total = 0
    for _ in range(n):
        total += len(json.loads(doc))
    return total


def lengths(n: int, parts: list[str]) -> int:
    # len() of a joined str of 4 KiB, ASCII but its last character: the count of its code points
    total = 0
    for _ in range(n):
        total += len("".join(parts))
    return total


kind = sys.argv[1]
n = int(sys.argv[2])
t = tuple([i * 7 % 64 for i in range(64)])
small_a = (1, 2, 3, 4)
small_b = (5, 6, 7, 8)
xs = [i * 3 for i in range(16)]
doc = '"' + "".join([chr(97 + i % 26) for i in range(4096)]) + '"'
parts = ["abcdefghijklmnop" for _ in range(255)] + ["abcdefghijklmnoé"]
start = perf_counter()
if kind == "tuple-item":
    result = items(n, t)
elif kind == "tuple-slice":
    result = slices(n, t)
elif kind == "tuple-concat":
    result = concats(n, small_a, small_b)
elif kind == "tuple-of-list":
    result = of_lists(n, xs)
elif kind == "json-string":
    result = scans(n, doc)
elif kind == "text-len":
    result = lengths(n, parts)
else:
    raise ValueError("unknown workload")
elapsed = perf_counter() - start
print(result, elapsed)
