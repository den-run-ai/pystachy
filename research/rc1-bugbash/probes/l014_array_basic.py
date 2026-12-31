import array
a = array.array("i", [1, 2, 3])
a.append(4)
a.extend([5, 6])
print(a, a[2], len(a), sum(a), a.tolist())
b = array.array("d", [1.5, 2.5])
print(b, b.typecode, b.itemsize)
