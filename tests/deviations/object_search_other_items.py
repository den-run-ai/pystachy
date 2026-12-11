# Documented deviation (docs/language/compatibility.md#containers-and-evaluation-order): where no
# module opts in to dynamic Any, an object value searched for in a list whose items are not
# numbers, bools, strs, None or tuples of them is converted to the item type first, as the
# search's typing asks, as it is in d.keys() and d.items() written in the test. A value of another
# type, or a list made of object values, then raises TypeError, where CPython compares it with
# each item or looks it up (here it would print False, True and False). A value of the item type
# is found as CPython finds it. A keys() view kept in a variable is a list, so an unhashable value
# is compared with each key and not found, where CPython raises TypeError.


class C:
    def __init__(self, v: int) -> None:
        self.v = v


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
ks = d.keys()
u: object = [1]
try:
    print(u in ks)
except TypeError as e:
    print("TypeError", e)
