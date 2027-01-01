# flush() enables tell() again after a loop's next(), as CPython's TextIOWrapper does. Where no
# read took a chunk while tell() was enabled, CPython has no snapshot of its decoder, and tell() is
# where its read-ahead ended (its buffer's position); after one, it is the next line's position.
import os
import tempfile

d = tempfile.mkdtemp()
p = os.path.join(d, "t.txt")
with open(p, "w") as f:
    for i in range(1000):
        f.write("line %04d\n" % i)
with open(p) as f:
    print(next(f), end="")
    f.flush()
    print(f.tell(), f.seek(0, 1))
    print(f.readline(), end="")
    print(f.tell())
with open(p) as f:
    print(f.readline(), end="")
    print(next(f), end="")
    f.flush()
    print(f.tell())
with open(p) as f:
    for i in range(900):
        next(f)
    f.flush()
    print(f.tell())
    for i in range(50):
        f.readline()
    print(f.tell())
with open(p, encoding="latin-1") as f:
    next(f)
    f.flush()
    print(f.tell())
with open(p, "r+") as f:
    next(f)
    f.flush()
    print(f.tell())
    f.write("X")
    f.flush()
    print(f.tell())
os.remove(p)
os.rmdir(d)
