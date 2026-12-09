# pystachy: dynamic-any
# | of an OrderedDict, Counter or defaultdict held as an Any value and a value that is no mapping,
# in both orders (#1982): CPython's TypeError, which names both operands' types
from collections import Counter, OrderedDict, defaultdict
from typing import Any

dd0: defaultdict[str, int] = defaultdict(int)
for o in [OrderedDict({"a": 1}), Counter({"a": 1}), dd0]:
    for x in [5, None, "a", [1], {1}, (1,), 2.5, True]:
        try:
            print(x | o)
        except TypeError as e:
            print(e)
        try:
            print(o | x)
        except TypeError as e:
            print(e)
