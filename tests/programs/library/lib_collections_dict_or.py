# | of a typed dict and an OrderedDict, Counter or defaultdict, in both orders (#1982). With the
# dict on the left, CPython asks the mapping's reflected method first where its class overrides
# dict's (odict_or, defdict_or: an OrderedDict, a defaultdict of the mapping's factory); a
# Counter's is dict's own, a new dict. With the mapping on the left, its own |; a Counter's
# declines a dict, whose | then makes a new dict of the counts and the dict's items
from collections import Counter, OrderedDict, defaultdict


def left() -> dict[str, int]:
    print("left")
    return {"x": 1}


def right() -> OrderedDict[str, int]:
    print("right")
    return OrderedDict({"y": 2})


z: dict[str, int] = {"b": 1, "a": 0}
w: OrderedDict[str, int] = OrderedDict({"a": 2, "c": 3})
c: Counter[str] = Counter({"a": 5, "d": 1})
dd: defaultdict[str, int] = defaultdict(int)
dd["a"] = 4
dd["e"] = 6
r1 = z | w
print(type(r1).__name__, r1, list(r1.keys()))
r2 = w | z
print(type(r2).__name__, r2, list(r2.keys()))
r3 = z | c
print(type(r3).__name__, r3, list(r3.keys()))
r4 = c | z
print(type(r4).__name__, r4, list(r4.keys()))
r5 = z | dd
print(type(r5).__name__, r5, list(r5.keys()))
r6 = dd | z
print(type(r6).__name__, r6, list(r6.keys()))
print(r5["new"], r6["new"], len(dd))
print(z, w, c, dd)
print(left() | right())
n: OrderedDict[str, int] | None = None
try:
    print(z | n)
except TypeError as e:
    print(e)
