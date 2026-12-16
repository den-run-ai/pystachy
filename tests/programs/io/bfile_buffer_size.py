# One full buffer is a direct write. Several smaller writes can fill
# that same buffer without sending anything to the OS.
import os
import tempfile

d = tempfile.mkdtemp()
p = d + "/buffer"
with open(p, "wb", buffering=4) as f:
    print(f.write(b"a"), f.tell(), os.path.getsize(p))
    print(f.write(b"bcd"), f.tell(), os.path.getsize(p))
    print(f.write(b"e"), f.tell(), os.path.getsize(p))
    print(f.write(b"fghi"), f.tell(), os.path.getsize(p))
    f.flush()
    print(f.tell(), os.path.getsize(p))
print(open(p, "rb").read())
os.remove(p)
os.rmdir(d)
