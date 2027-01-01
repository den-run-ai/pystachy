# A loop's next() over a text file disables tell() until a next() finds the end or seek() runs,
# as CPython's TextIOWrapper does (#2299); readline() and readlines() do not.
import os
import tempfile

d = tempfile.mkdtemp()
p = os.path.join(d, "t.txt")
with open(p, "w") as f:
    f.write("a\nb\nc\n")
with open(p) as f:
    for line in f:
        try:
            f.tell()
        except OSError as e:
            print("OSError", e)
        break
    try:
        f.seek(0, 1)
    except OSError as e:
        print("OSError", e)
    print(f.seek(0), f.tell(), repr(f.readline()), f.tell())
    print(next(f), end="")
    print(f.readlines(), f.tell())
    f.seek(0)
    for line in f:
        pass
    print(f.tell())
os.remove(p)
os.rmdir(d)
