# An object value searched for in a list of lists of ints (#2052): each item is compared with it
# in turn (identity, then ==), as CPython does. The value may be a list that equals an item, a
# value of another type, or an object whose __eq__ answers, also by changing the list.
ll = [[1], [2]]
l: object = [2]
print(l in ll, l not in ll, ll.count(l), ll.index(l))
ll.remove(l)
print(ll)
ll = [[1], [0, 2]]
others: list[object] = [True, [True], [0.0, 2.0], (1,), "w", None, [], [0, 2, 3]]
for o in others:
    print(o in ll, ll.count(o))
inner = [2]
ll = [[1], inner]
same: object = inner
print(same in ll, ll.index(same))
inner.append(3)
grown: object = [2, 3]
print(grown in ll, ll.count(grown))
empty: object = []
ll.append([])
print(empty in ll, ll.index(empty))
missing: object = [9]
try:
    ll.index(missing)
except ValueError as e:
    print("ValueError", e)
try:
    ll.remove(missing)
except ValueError as e:
    print("ValueError", e)


class Size:
    def __init__(self, n: int) -> None:
        self.n = n

    def __eq__(self, o: object) -> bool:
        return isinstance(o, list) and len(o) == self.n


ll = [[1], [1, 2], [1, 2, 3]]
two: object = Size(2)
print(two in ll, ll.index(two), ll.count(two))
ll.remove(two)
print(ll)


class Clear:
    def __eq__(self, o: object) -> bool:
        print("eq", o, len(ll))
        ll.clear()
        return False


c: object = Clear()
print(c in ll, ll)
ll.extend([[4], [5]])
try:
    ll.remove(c)
except ValueError as e:
    print("ValueError", e)
print(ll)


def find(ll: list[list[int]], x: object) -> bool:
    return x in ll


print(find([[1], [2]], [2]), find([], [1]), find([[1]], [1, 1]))
maybe: list[list[int] | None] = [None, [1]]
no: object = None
one: object = [1]
print(no in maybe, one in maybe, maybe.index(one), maybe.count(no))
mixed: list[int | list[int]] = [1, [2]]
word: object = "w"
print(word in mixed, mixed.count(one), two in mixed)
xs: list[object] = [[2], [3], 1]
ll = [[1], [2]]
print([x in ll for x in xs], [ll.count(x) for x in xs])
