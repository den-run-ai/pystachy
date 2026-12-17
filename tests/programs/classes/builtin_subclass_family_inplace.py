# A list or dict subclass object stored among list[int] or dict[str, int] items is held in the
# family's union (#1804). +=, *= and |= on such an item read back from its container change
# the object in place, as list.__iadd__, list.__imul__ and dict.__ior__ do, and the name or
# item keeps the same object of its class (#2110).
class Stack(list[int]):
    pass


class Bag(dict[str, int]):
    pass


def merge(target: dict[str, int], extra: dict[str, int]) -> None:
    target |= extra


def grow(row: list[int]) -> None:
    row += [0]
    row *= 2


bags: list[dict[str, int]] = [{"a": 1}]
bags.append(Bag(y=2))
b = bags[1]
bags[1] |= {"z": 3}
merge(bags[1], {"w": 4})
c = bags[1]
c |= {"v": 5}
bags[1] |= [("p", 6)]
print(type(bags[1]).__name__, bags[1] is b, c is b, b, bags[0])

xs = [[1]]
xs.append(Stack([4]))
s = xs[1]
xs[1] += [6]
xs[0] += [2]
print(type(xs[1]).__name__, xs[1] is s, s, xs)
ys: list[list[int]] = [[1]]
ys.append(Stack([4]))
u = ys[1]
u += [7]
u *= 2
print(type(u).__name__, u is ys[1], ys)
d = {"a": [1]}
d["b"] = Stack([2])
d["b"] += [3]
grow(d["b"])
for k in d:
    w = d[k]
    w *= 2
print(type(d["b"]).__name__, d)
