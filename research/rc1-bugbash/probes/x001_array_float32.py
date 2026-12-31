import array
a = array.array("f", [0.1, 1.5, 1e-3])
print(a[0], a.tolist(), a.itemsize)
a[1] = 3.3
print(a[1], sum(a))
