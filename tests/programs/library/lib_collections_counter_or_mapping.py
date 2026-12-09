# | of a Counter and an OrderedDict or defaultdict, in both orders (#1982): a Counter's | declines
# what is no Counter, after which the other mapping's | makes one of its own class, of the
# Counter's items and its own in CPython's order (odict_or, defdict_or)
from collections import Counter, OrderedDict, defaultdict

w: OrderedDict[str, int] = OrderedDict({"b": 2})
c: Counter[str] = Counter({"b": 3, "c": 1})
dd: defaultdict[str, int] = defaultdict(int)
dd["d"] = 4
r1 = w | c
print(type(r1).__name__, r1)
r2 = c | w
print(type(r2).__name__, r2)
r3 = dd | c
print(type(r3).__name__, r3)
r4 = c | dd
print(type(r4).__name__, r4, r4["new"])
r5 = c | Counter({"b": 1, "e": 2})
print(type(r5).__name__, r5)
