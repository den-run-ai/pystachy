# pystachy: dynamic-any
from typing import Any

x = int("1000")
y = int("2000")
a: Any = x
b: Any = y
r = range(x, y, x)
print(r.start is a, r.stop is b, r.step is a)
first: Any = next(iter(r))
item: Any = r[0]
back: Any = next(reversed(r))
length: Any = len(range(x))
print(first is a, item is a, back is a, length is a)
s = r[:]
print(s.start is a, s.stop is b, s.step is a)
for v in range(x, y, x):
    w: Any = v
    print(w is a)
