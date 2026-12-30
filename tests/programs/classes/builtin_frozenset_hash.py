# Objects of a class deriving from frozenset hash as frozensets do and are equal to frozensets
# and sets of their elements, so they serve as dict keys and set elements; objects of a class
# deriving from set, or from frozenset with __eq__ alone, are unhashable.
class Key(frozenset[int]):
    pass


class Tags(set[int]):
    pass


class EqOnly(frozenset[int]):
    def __eq__(self, other: object) -> bool:
        return True


class Hashed(set[int]):
    def __hash__(self) -> int:
        return 7

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Hashed) and len(self) == len(other)


d = {Key([1]): "one"}
d[Key([1, 2])] = "two"
d[Key([2, 1])] = "TWO"
print(Key([1]) in d, d.get(Key([1]), "missing"), d.get(Key([3]), "missing"), len(d), sorted(d.values()))
print(hash(Key([5, 6])) == hash(frozenset([6, 5])), hash(Key()) == hash(Key([1]) - {1}))
s = {Key([3]), Key([3]), Key([4])}
print(len(s), Key([4]) in s, sorted(len(k) for k in s))
print({Key([7]): 0})
try:
    print(hash(Tags()))
except TypeError as e:
    print("TypeError:", e)
try:
    print(hash(EqOnly()))
except TypeError as e:
    print("TypeError:", e)
try:
    t = {Tags([1]): 1}
    print(len(t))
except TypeError as e:
    print("TypeError:", e)
h = {Hashed([1]): "a"}
print(h[Hashed([2])], hash(Hashed()), Hashed([1]) in h)
