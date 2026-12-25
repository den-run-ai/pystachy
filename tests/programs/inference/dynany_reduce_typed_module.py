# pystachy: dynamic-any
# math.fsum() and math.prod() in modules that compile Any statically (lib's statistics and a
# typed helper) take an opted-in caller's Any items as CPython does
import statistics
from typing import Any, Iterator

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


# The items of an Any iterable as they come, not a list of them made first: an item added while
# the sum runs is summed, and a generator stops at the item that fails
class Grow:
    def __init__(self, items: list[Any]) -> None:
        self.items = items

    def __float__(self) -> float:
        self.items.append(2.0)
        return 1.0


growing: list[Any] = []
growing.append(Grow(growing))
boxed: Any = growing
print(typedreduce.total(boxed))


def gen() -> Any:
    vals: list[Any] = [2, "x", 3]
    for v in vals:
        print("yield", v)
        yield v


g: Any = gen()
try:
    print(typedreduce.total(g))
except TypeError as e:
    print("TypeError", e)
g2: Any = (x for x in [2, 3, 4])
print(typedreduce.product_from(g2, 2), typedreduce.product(gen()))


# A generator of Any items handed to the typed module as it is, or as an opted-in generator
# expression: fsum() stops at the item that fails, before the generator prints "after", and
# prod() takes each item as it comes
def items() -> Iterator[Any]:
    yield 2
    yield "x"
    print("after")
    yield 3


for xs in [items(), (x for x in items())]:
    try:
        print(typedreduce.total(xs))
    except TypeError as e:
        print("TypeError", e)
print(typedreduce.product(items()), typedreduce.product_from(items(), 2))
