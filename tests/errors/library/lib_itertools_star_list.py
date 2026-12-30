# error: unpacking a list[list[int]] into the arguments of itertools.zip_longest() is not supported: its *iterables would be a tuple of list[int] items, which a tuple of run-time length cannot hold (runtime-length tuple elements must be int, float, bool, str or their optional types, or objects of the program's classes (not exceptions or NamedTuples))
# a list unpacked into zip_longest()'s (or product()'s, chain()'s) iterables is a number of
# arguments the program knows only as it runs (lib/compatibility.md): chain.from_iterable()
# takes a list of iterables
from itertools import zip_longest

rows = [[1, 2, 3], [4, 5]]
print(list(zip_longest(*rows)))
