# pystachy: dynamic-any
# lib's itertools over lists under dynamic Any: each generator calls its iterator's __next__
# inside try, and an int past the small range keeps its identity through them
from itertools import accumulate, chain, dropwhile, islice, pairwise, takewhile, zip_longest
from typing import Any

xs = [1, 2, 3, 4]
print(list(islice(xs, 2)), list(islice(xs, 1, 3)))
print(list(takewhile(lambda v: v < 3, xs)), list(dropwhile(lambda v: v < 3, xs)))
print(list(chain(xs, [5])), list(zip_longest(xs[:2], [9])), list(accumulate(xs)), list(pairwise(xs)))
big: Any = 2 ** 62
print(next(islice([big], 1)) is big, next(takewhile(lambda v: True, [big])) is big)
