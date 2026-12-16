# index(), count() and remove() of lists of one item type held in variables, given an object's
# value (#2052): the items compared with it in turn as CPython does; index()'s start and stop
# clamped to the list as CPython clamps them (an object's value or an object with __index__ by
# its index), and CPython's ValueError where no item equals the value


class I:
    def __index__(self) -> int:
        print("I.index")
        return 1


two: object = 2
a: object = "a"
xs = [1, 2, 3, 2]
print(xs.index(two), xs.index(two, 2), xs.index(two, -1), xs.index(two, 0, 2), xs.index(two, True))
start: object = 2
print(xs.index(two, start), xs.index(two, I()), xs.index(two, -9, 9))
for st in [1, 2]:
    try:
        print(xs.index(two, st, 3))
    except ValueError as e:
        print("ValueError", e)
try:
    xs.index(a)
except ValueError as e:
    print("ValueError", e)
f: object = 2.0
t: object = True
print(xs.count(two), xs.count(f), xs.count(a), [0, 1, 1].count(t))
xs.remove(f)
print(xs)
try:
    xs.remove(a)
except ValueError as e:
    print("ValueError", e)
strs = ["a", "b", "a"]
print(strs.index(a), strs.count(a), strs.count(two))
strs.remove(a)
print(strs)
