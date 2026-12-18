# pystachy: dynamic-any
# math.fsum() and math.prod() in modules that compile Any statically (lib's statistics and a
# typed helper) take an opted-in caller's Any items as CPython does
import statistics
from typing import Any

import typedreduce

nan = float("nan")
inf = float("inf")
print(statistics.fmean([10, 2.5]), statistics.fmean([1, 2, 3, 4]))
print(statistics.fmean([10, nan]), statistics.fmean([nan, inf]), statistics.fmean([10, inf]))
try:
    statistics.fmean([inf, -inf])
except ValueError as e:
    print("ValueError", e)

mixed: list[Any] = [1, 2.5, True, 2 ** 40]
print(typedreduce.total(mixed), typedreduce.product(mixed))
print(typedreduce.total(tuple(mixed)))
box: Any = [1.5, 2, False]
print(typedreduce.total(box))
empty: list[Any] = []
print(typedreduce.total(empty), typedreduce.product(empty))
print(typedreduce.product_from([2, 3], 5), typedreduce.product_from([2, 0.5], 1.5))
words: list[Any] = [2, "ab"]
print(typedreduce.product(words))
held: list[Any] = [1, "x"]
try:
    typedreduce.total(held)
except TypeError as e:
    print("TypeError", e)
bad: Any = 5
try:
    typedreduce.total(bad)
except TypeError as e:
    print("TypeError", e)
