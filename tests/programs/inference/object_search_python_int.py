# pystachy: python-int
# An object value searched for in a list of promoting ints (#2052): an item past 64 bits is
# compared as the int it is, with an int, a float or a bool, and a str, None or a tuple is not equal
xs = [2**70, 1, -(2**64), 2**63, 5]
o0: object = 2**70
print(repr(o0), o0 in xs, xs.count(o0))
o1: object = 2.0**70
print(repr(o1), o1 in xs, xs.count(o1))
o2: object = 1
print(repr(o2), o2 in xs, xs.count(o2))
o3: object = True
print(repr(o3), o3 in xs, xs.count(o3))
o4: object = 1.0
print(repr(o4), o4 in xs, xs.count(o4))
o5: object = -(2**64)
print(repr(o5), o5 in xs, xs.count(o5))
o6: object = float(-(2**64))
print(repr(o6), o6 in xs, xs.count(o6))
o7: object = 2**63
print(repr(o7), o7 in xs, xs.count(o7))
o8: object = 2**63 - 1
print(repr(o8), o8 in xs, xs.count(o8))
o9: object = "a"
print(repr(o9), o9 in xs, xs.count(o9))
o10: object = None
print(repr(o10), o10 in xs, xs.count(o10))
o11: object = 2**71
print(repr(o11), o11 in xs, xs.count(o11))
o12: object = (1, 2)
print(repr(o12), o12 in xs, xs.count(o12))
o13: object = 5.5
print(repr(o13), o13 in xs, xs.count(o13))
w: object = 2**63
print(xs.index(w), xs.index(w, 1, 4))
try:
    xs.index(w, 0, 3)
except ValueError as e:
    print("ValueError", e)
z: object = -(2**64)
xs.remove(z)
print(xs)
pairs = [(2**70, 1), (3, 4)]
p: object = (2**70, 1)
q: object = (2**70, 2)
print(p in pairs, q in pairs, pairs.count(p))
