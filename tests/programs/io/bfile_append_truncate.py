# A buffered append becomes visible at EOF when truncate() flushes it.
# The pending position before that flush is not the default truncate size.
import os
import tempfile

d = tempfile.mkdtemp()
p = d + "/buffer"


def seed() -> None:
    with open(p, "wb") as f:
        f.write(b"0123456789")


def check(f) -> None:
    f.seek(1)
    f.write(b"xx")
    print(f.tell(), f.truncate(), f.tell(), os.path.getsize(p))
    print(open(p, "rb").read())
    f.seek(1)
    f.write(b"yy")
    print(f.tell(), f.truncate(11), f.tell(), os.path.getsize(p))


seed()
with open(p, "ab") as f:
    check(f)
print(open(p, "rb").read())
seed()
with open(p, "a+b") as f:
    check(f)
print(open(p, "rb").read())
os.remove(p)
os.rmdir(d)
