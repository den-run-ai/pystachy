import array
a = array.array("I", [1, 256])
b = a.tobytes()
c = array.array("I")
c.frombytes(b)
print(len(b), c.tolist(), c == a)
