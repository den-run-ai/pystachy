# An object's value searched for in a list of ints, strs and floats (#2052): each item compared
# with it in turn, as CPython's list_contains compares them; the value is never converted to
# the list's item type, which crashed where the list held more than one type
x: object = "w"
mixed = [1, "w", 2.5]
y: object = 3
z: object = 2.5
print(x in mixed, y in mixed, z in mixed, y not in mixed)
print(mixed.index(x), mixed.count(z), mixed.count(y))
mixed.remove(x)
print(mixed)
