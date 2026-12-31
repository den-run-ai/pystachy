# tell() of a text file right after a read that ended at a carriage return, with newline None or
# "", raises NotImplementedError: CPython's decoder then holds the "\r" back, and its tell() gives
# a cookie that carries that state past 64 bits (2**128 + 2**96 + 2 for these reads; #2299).
# After read() to the end, or a line that ends in "\r\n", tell() is the position in bytes.
import os
import tempfile

d = tempfile.mkdtemp()
p = os.path.join(d, "t.txt")
with open(p, "w", newline="") as f:
    f.write("a\rb\r\nc")
for nl in [None, ""]:
    with open(p, newline=nl) as f:
        print(repr(f.read(2)))
        try:
            print(f.tell())
        except NotImplementedError as e:
            print("NotImplementedError:", e)
        f.seek(0)
        print(repr(f.read()), f.tell())
with open(p) as f:
    print(repr(f.readline()), repr(f.readline()), f.tell())
os.remove(p)
os.rmdir(d)
