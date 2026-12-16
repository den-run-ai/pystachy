# pystachy: python-int
# An object value searched for in a list of lists of promoting ints (#2052): an item past 64 bits
# is compared as the int it is
ll = [[1], [2**70]]
x: object = [2**70]
y: object = [2]
z: object = [2.0**70]
print(x in ll, ll.count(x), ll.index(x), y in ll, z in ll)
ll.remove(x)
print(ll)
