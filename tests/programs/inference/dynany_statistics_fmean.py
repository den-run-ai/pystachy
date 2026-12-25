# pystachy: dynamic-any
# math.fsum() of a list of Any items in typed code that a module with dynamic Any calls, as
# lib/statistics.py's fmean() takes a JSON document's numbers: each item a float as
# PyFloat_AsDouble() makes it, in order, with CPython's errors.
import json
import statistics
from typing import Any

doc: Any = json.loads('[{"n": 4, "r": 1.5}, {"n": 12, "r": 2}, {"n": 7, "r": 0.25}, {"n": 4, "r": 3.5}]')
counts = [row["n"] for row in doc]
ratios = [row["r"] for row in doc]
print(statistics.fmean(counts), statistics.fmean(ratios), statistics.fmean(counts, ratios))
print(statistics.fmean(tuple(ratios)), statistics.fmean([True, 2, 2.5]), statistics.fmean([row["n"] for row in doc[:1]]))
print(statistics.median(counts), statistics.median_low(ratios), statistics.mode(counts), statistics.quantiles(counts))
# cancellation, as fsum() sums exactly
exact: Any = [1e16, 1.0, -1e16, 1.0]
print(statistics.fmean(exact), sum(exact) / len(exact))


class Half:
    def __float__(self) -> float:
        return 0.5


class Index:
    def __index__(self) -> int:
        return 3


objects: Any = [Half(), Index(), 1]
print(statistics.fmean(objects))
empty: Any = []
try:
    print(statistics.fmean(empty))
except statistics.StatisticsError as error:
    print("StatisticsError", error)

def attempt(data: Any) -> None:
    # (an Any value that is a list, where the lists above are lists of Any items)
    try:
        print(statistics.fmean(data))
    except TypeError as error:
        print("TypeError", error)


strs: Any = ["4", 1]
nones: Any = [None]
lists: Any = [1, [2]]
attempt(strs)
attempt(nones)
attempt(lists)
attempt(counts)
attempt((1, 2.5))
for wrong in [strs, nones, lists]:
    try:
        print(statistics.fmean([item for item in wrong]))
    except TypeError as error:
        print("TypeError", error)
