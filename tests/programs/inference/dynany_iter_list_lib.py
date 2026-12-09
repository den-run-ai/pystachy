# pystachy: dynamic-any
# collections' containers, whose __iter__ and __reversed__ return iter() of a list (-> Iterator[T]),
# iterated and reversed through Any, as CPython does (once a run-time TypeError).
from collections import Counter, OrderedDict, deque, defaultdict
from typing import Any


def show(x: Any) -> None:
    try:
        print(type(x).__name__, list(x), sorted(x))
        if not isinstance(x, Counter):
            print(list(reversed(x)))
    except TypeError as e:
        print("TypeError:", e)


c: Counter[str] = Counter("abca")
show(c)
o: OrderedDict[str, int] = OrderedDict()
o["x"] = 1
o["y"] = 2
show(o)
d: deque[int] = deque([3, 1, 2])
show(d)
dd: defaultdict[str, int] = defaultdict(int)
dd["k"] += 1
show(dd)
