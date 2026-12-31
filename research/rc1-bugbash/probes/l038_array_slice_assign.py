import array
a = array.array("l", range(6))
a[1:3] = array.array("l", [10, 20, 30])
print(a.tolist())
del a[::2]
print(a.tolist())
print(a * 2, a + a)
