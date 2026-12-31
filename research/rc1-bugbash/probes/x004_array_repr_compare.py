import array
a = array.array("i", [1, 2])
b = array.array("i", [1, 3])
print(repr(a), repr(array.array("d")), a < b, a == array.array("i", [1, 2]), a != b)
print(str(array.array("f", [0.5])))
