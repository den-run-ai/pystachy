import array, tempfile, os
print(array.typecodes)
a = array.array("h", [1, -2, 3])
fd, p = tempfile.mkstemp()
os.close(fd)
with open(p, "wb") as f:
    a.tofile(f)
b = array.array("h")
with open(p, "rb") as f:
    b.fromfile(f, 3)
print(b.tolist())
os.remove(p)
