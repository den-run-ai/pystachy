# An object's value searched for with in and not in, in lists of one item type held in variables
# (#2052): the items compared with it in turn (identity, then ==), as CPython does, so a value of
# another type is found where an item equals it and not found otherwise, raising nothing. The
# lists hold numbers, bools, strs, None, unions of these or tuples of them


class C:
    def __init__(self, v: int) -> None:
        self.v = v

    def __eq__(self, o: object) -> bool:
        print("C.eq", o)
        return o == self.v


a: object = "a"
two: object = 2
one: object = 1
ints = [1, 2, 3]
strs = ["a", "b"]
floats = [0.5, 2.0]
bools = [False, True]
print(a in ints, two in ints, a not in ints, two not in ints)
print(a in strs, two in strs, a in floats, two in floats)
print(one in bools, a in bools, one in floats)
pair: object = (1, 2)
near: object = (1.0, 2)
inner: object = [1, 2]
pairs = [(0, 1), (1, 2)]
named = [("a", 0.5), ("b", 1.5)]
print(pair in pairs, near in pairs, inner in pairs, pair in named)
print(pairs.count(near), pairs.index(pair), named.count(("b", 1.5)))
c: object = C(2)
print(c in ints, ints.count(c), c in strs, c in pairs)
none: object = None
opts: list[int | None] = [1, None]
print(none in opts, one in opts, a in opts)
