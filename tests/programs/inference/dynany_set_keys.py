# pystachy: dynamic-any
# Sets and frozensets of Any values as keys and elements (#775): a frozenset hashes as CPython's
# (of its elements' hashes), so it is a dict key and a set's element; a set is unhashable where it
# would be stored, but in, discard() and remove() look one up as the frozenset of its elements,
# as CPython's set does, and remove()'s KeyError names the set itself.
from typing import Any

k1: Any = frozenset({1, 2})
k2: Any = frozenset({2, 1})
m: Any = {k1: "a"}
print(m[k2], k2 in m, hash(k1) == hash(k2), k1 == k2)
m[frozenset()] = "empty"
print(len(m), m[frozenset()])
members: Any = {frozenset({1}), 2, (3, frozenset({4}))}
q: Any = {1}
one: Any = frozenset({1})
holder: Any = (q, 1)
pair: Any = (3, frozenset({4}))
print(q in members, one in members, {4} in members, pair in members, {1} in members)
members.discard(q)
print(len(members), one in members)
for k in range(6):
    try:
        if k == 0:
            members.remove({7})
        elif k == 1:
            members.add({8})
        elif k == 2:
            m[q] = 1
        elif k == 3:
            print([1] in members)
        elif k == 4:
            print(q in m)
        else:
            print(hash(holder))
    except (KeyError, TypeError) as err:
        print(type(err).__name__, err)
members.add(frozenset({7}))
members.remove({7})
print(len(members), 2 in members)
nested: Any = {frozenset({frozenset({1})})}
inner: Any = frozenset({frozenset({1})})
print(inner in nested, len(nested))
