# Documented deviation (docs/language/compatibility.md#containers-and-evaluation-order): where no
# module opts in to dynamic Any, an object value searched for in a typed list is compared with each
# item only where the list's items and the value are numbers, bools, strs, None or tuples of them.
# Otherwise the value is converted to the item type first, as the search's typing asks, as it is in
# d.keys() and d.items() written in the test: a value of another type, or a list made of object
# values, raises TypeError where CPython compares it with each item or looks it up (after the first
# line, CPython prints False, True, False, True, False, False, False, TypeError, 1, False and
# False), also in a list of a union with such a member (a nested list). A value of the item type is
# found as CPython finds it (the last line: 1, as CPython's). A dict's keys() kept in a variable is a
# list, so an object whose __hash__ disagrees with its __eq__ is not compared with each key there,
# and nor is a tuple of more than 64 values in all.


class C:
    def __init__(self, v: int) -> None:
        self.v = v


class E:
    def __eq__(self, o: object) -> bool:
        return o == 2

    def __hash__(self) -> int:
        return 12345


c: object = C(2)
cs = [C(1), C(2)]
cs.append(c)
print(c in cs, cs.count(c))
two: object = 2
try:
    print(two in cs)
except TypeError as e:
    print("TypeError", e)
inner: object = [1, 2]
lists = [[0], [1, 2]]
try:
    print(inner in lists)
except TypeError as e:
    print("TypeError", e)
d = {1: "a"}
a: object = "a"
try:
    print(a in d.keys())
except TypeError as e:
    print("TypeError", e)
ints = [1, 2, 3]
x: object = E()
try:
    print(x in ints)
except TypeError as e:
    print("TypeError", e)
pairs = [(0, 1), (1, 2)]
try:
    print(inner in pairs)
except TypeError as e:
    print("TypeError", e)
held: object = (x, 1)
try:
    print(held in pairs)
except TypeError as e:
    print("TypeError", e)
ks = d.keys()
try:
    print(x in ks)
except TypeError as e:
    print("TypeError", e)
u: object = [1]
try:
    print(u in ks)
except TypeError as e:
    print("TypeError", e)
try:
    print(ints.count(x))
except TypeError as e:
    print("TypeError", e)
shared: object = 0
for _ in range(40):
    shared = (shared, shared)
try:
    print(shared in ints)
except TypeError as e:
    print("TypeError", e)
nested: list[int | list[int]] = [1, [2]]
word: object = "w"
try:
    print(word in nested)
except TypeError as e:
    print("TypeError", e)
one: object = 1
print(nested.count(one))
