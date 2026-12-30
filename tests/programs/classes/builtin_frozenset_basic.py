# A class deriving from frozenset: its items come from frozenset.__new__, its hash is a
# frozenset's, and its operators and copy() make plain frozensets.
class Key(frozenset[int]):
    def total(self) -> int:
        return sum(self)


k = Key([3, 1, 2])
print(repr(k), str(k), repr(Key()), len(k), 2 in k, 9 in k, k.total(), bool(Key()))
print(type(k).__name__, isinstance(k, frozenset), isinstance(k, set), isinstance(k, Key))
print(issubclass(Key, frozenset), issubclass(Key, set), issubclass(type(k), (list, frozenset)))
print(hash(k) == hash(frozenset([1, 2, 3])), k == frozenset([1, 2, 3]), k == {1, 2, 3}, {1, 2, 3} == k, k != {1})
print(k <= {1, 2, 3, 4}, k < {1, 2, 3}, k >= {1}, k > {1, 2, 3})
u = k | {4}
print(type(u).__name__, repr(u), repr(k & {1, 5}), repr(k - {1}), repr(k ^ {1, 7}), type({0} | k).__name__)
c = k.copy()
print(type(c).__name__, c is k, c == k, repr(c))
f = frozenset(k)
print(type(f).__name__, f is k, f == k)
print(repr(k.union([8])), repr(k.intersection([2, 3, 4])), repr(k.difference([1])), k.issubset([1, 2, 3]), k.isdisjoint([7]))
print(sorted(k), list(k), [x * 2 for x in k], tuple(k), max(k), min(k))
s = set(k)
s.add(0)
print(repr(s), repr(k))
g = frozenset([1, 2])
print(g.copy() is g, frozenset(g) is g)
