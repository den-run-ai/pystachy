# None as an element of a set[object] or a key of a dict[object, V]: membership, discard() and
# remove() find it as CPython does (no opt-in to dynamic Any; #2045's review)
s: set[object] = {1, None}
d: dict[object, str] = {None: "none", 1: "one"}
fs: frozenset[object] = frozenset([None, "a"])
xs: list[object] = [None, 1]
print(None in s, None in d, None not in d, None in fs, None in set(xs))
s.discard(None)
print(len(s), None in s)
s.add(None)
s.remove(None)
print(len(s))
try:
    s.remove(None)
except KeyError as e:
    print("KeyError", e)
print(d[None], d.get(None), None in d.keys())
