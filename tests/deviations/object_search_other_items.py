# Documented deviation (docs/language/compatibility.md#containers-and-evaluation-order).
# Searches of lists of classes and nested lists, and direct tests of dict keys,
# still convert an object to the item type. A stored keys view may need a hash,
# so its membership test still refuses objects and lists. CPython prints True 1,
# False, True, False, False, TypeError, False and 1.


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
x: object = E()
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
nested: list[int | list[int]] = [1, [2]]
word: object = "w"
try:
    print(word in nested)
except TypeError as e:
    print("TypeError", e)
one: object = 1
print(nested.count(one))
