import array
a = array.array("d")
a.fromlist([1.0, 2.0])
a.extend(array.array("d", [3.0]))
a.extend((4.0, 5.0))
print(a.tolist(), len(a))
try:
    a.extend(array.array("i", [1]))
except TypeError as e:
    print("TypeError", e)
