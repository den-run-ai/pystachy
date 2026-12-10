# In a "+" file, a write after reads goes where CPython's text layer stopped reading ahead:
# a chunk of 8,192 bytes, or, for a read(n) that wants more characters, n times the last
# chunk's bytes per character, so after read(10000) the write goes at 10000. A second
# read(n) that wants more than the first chunk gave reads at that ratio
import os
import tempfile

d = tempfile.mkdtemp()
p = d + "/big.txt"
f = open(p, "w")
f.write("abcdefghi\n" * 3000)
f.close()
f = open(p, "r+")
print(len(f.read(10000)))
f.write("XYZ")
f.close()
g = open(p)
print(g.read().find("XYZ"))
g.close()
f = open(p, "w")
f.write("aé€\n" * 6000)
f.close()
f = open(p, "r+")
print(len(f.read(3000)), len(f.read(9000)))
f.write("XYZ")
f.close()
with open(p, "rb") as h:
    print(h.read().find(b"XYZ"))
os.remove(p)
os.rmdir(d)
