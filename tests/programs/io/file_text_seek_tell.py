# seek() and tell() of a text file (#2299): tell() is a position in bytes, which seek() takes back,
# as is 0; a nonzero seek relative to the position or the end raises io.UnsupportedOperation.
import os
import tempfile

d = tempfile.mkdtemp()
p = os.path.join(d, "t.txt")
with open(p, "w+") as f:
    print(f.tell())
    f.write("héllo\nwörld\n")
    print(f.tell())
    print(f.seek(0), repr(f.read(3)), f.tell())
    print(repr(f.readline()), f.tell())
    mark = f.tell()
    print(repr(f.read()), f.tell())
    print(f.seek(mark), repr(f.readline()))
    print(f.seek(0, 2), f.seek(0, 1), f.tell())
    for args in [(1, 1), (1, 2), (-1, 0), (0, 3)]:
        try:
            f.seek(*args)
        except Exception as e:
            print(type(e).__name__, e)
    f.seek(3)
    f.write("LL")
    f.seek(0)
    print(repr(f.read()))
with open(p, "a") as f:
    print(f.tell())
with open(p, encoding="latin-1") as f:
    print(repr(f.read(2)), f.tell())
f = open(p)
f.close()
try:
    f.tell()
except ValueError as e:
    print("ValueError", e)
os.remove(p)
os.rmdir(d)
