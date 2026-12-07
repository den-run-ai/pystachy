# pystachy: dynamic-any
# Iteration of sets and frozensets held in Any values (#775): a for loop, the consumers that take
# every element (list, sorted, sum, min, max, any, all, enumerate, zip, str.join, unpacking,
# extending a list) and iter()/next(), in CPython's table order, with the RuntimeError of a set
# whose size changes while it is iterated, which stays an error after the size is restored.
from typing import Any

s: Any = {3, 1, 2}
f: Any = frozenset({9, 8})
e: Any = set()
words: Any = {"b"}
for v in s:
    print(v, end=" ")
print()
print(list(s), sorted(s), sorted(f, reverse=True), sum(s), sum(f), min(s), max(f), any(s), all(e), any(e))
print(list(enumerate(s)), list(zip(s, f)), ",".join(words), max(e, default=-1), sorted(s, key=lambda v: -v))
a, b, c = s
print(a, b, c)
first, *rest = f
print(first, rest)
lst: Any = [0]
lst.extend(s)
lst += f
print(lst)
it: Any = iter(f)
print(next(it), next(it), next(it, None))
for k in range(4):
    try:
        if k == 0:
            x, y = s
        elif k == 1:
            for v in s:
                s.add(v * 10)
        elif k == 2:
            print(min(e))
        else:
            print(",".join(s))
    except (ValueError, RuntimeError, TypeError) as err:
        print(type(err).__name__, err)
print(sorted(s))
g: Any = {1, 2}
it2: Any = iter(g)
print(next(it2))
g.add(3)
for k in range(2):
    try:
        print(next(it2))
    except RuntimeError as err:
        print("RuntimeError", err)
    g.discard(3)
total = 0
for v in s:
    total += v
print(total)
