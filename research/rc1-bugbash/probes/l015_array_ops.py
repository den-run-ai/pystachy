import array
a = array.array("h", [3, 1, 2])
a.reverse()
print(a.tolist(), a.index(1), a.count(3))
a.insert(0, 9)
a.remove(1)
print(a.pop(), a.tolist(), a[::-1].tolist())
