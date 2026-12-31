import tempfile, os
fd, path = tempfile.mkstemp(prefix="pys", suffix=".dat")
os.write(fd, b"abc")
os.close(fd)
with open(path, "rb") as f:
    print(f.read())
os.remove(path)
print(os.path.exists(path), os.path.basename(path).startswith("pys"))
