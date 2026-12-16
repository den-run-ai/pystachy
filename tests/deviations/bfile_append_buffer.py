# In "a+b" mode, seeking within the previous read buffer flushes a write to EOF.
# CPython can read the pending write in place (b'hello!world') before it appends
# the byte on close. Both count the pending byte from position 5 for tell().
import os
import tempfile

d = tempfile.mkdtemp()
p = os.path.join(d, "a.bin")
with open(p, "wb") as f:
    f.write(b"hello world")
with open(p, "a+b") as f:
    f.seek(0)
    f.read(5)
    f.write(b"!")
    print(f.tell())
    f.seek(0)
    print(f.read())
print(open(p, "rb").read())
