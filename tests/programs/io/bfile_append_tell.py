# The logical position follows a seek until the OS appends pending bytes.
import os
import tempfile

d = tempfile.mkdtemp()
p = d + "/buffer"


def seed() -> None:
    with open(p, "wb") as f:
        f.write(b"0123456789")


def show(f) -> None:
    print(f.tell(), f.seek(1), f.write(b"xx"), f.tell(), os.path.getsize(p))
    f.flush()
    print(f.tell(), os.path.getsize(p))
    print(f.seek(2), f.write(b"abcd"), f.tell(), os.path.getsize(p))


seed()
with open(p, "ab", buffering=4) as f:
    show(f)
print(open(p, "rb").read())
seed()
with open(p, "a+b", buffering=4) as f:
    show(f)
print(open(p, "rb").read())
os.remove(p)
os.rmdir(d)
