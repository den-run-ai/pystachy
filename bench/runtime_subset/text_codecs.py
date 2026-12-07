"""The Latin-1 codec, which moved to runtime.py: a Latin-1 file's reads and writes, bytes.decode() and
str.encode(). One byte in eight is past 0x7F. Inputs and files are made before timing."""
import os
import sys
import tempfile
from time import perf_counter


def file_read(n: int, path: str) -> int:
    # read() of a whole Latin-1 file: each byte past 0x7F becomes two bytes of UTF-8 in the str
    total = 0
    for i in range(n):
        with open(path, encoding="latin-1") as f:
            total += len(f.read())
    return total


def file_lines(n: int, path: str) -> int:
    # readline() of short lines: a decode for each
    total = 0
    for i in range(n):
        with open(path, encoding="latin-1") as f:
            for line in f:
                total += len(line)
    return total


def file_write(n: int, text: str) -> int:
    # write() to a Latin-1 file: the text's characters become a byte each
    total = 0
    with open(os.devnull, "w", encoding="latin-1") as f:
        for i in range(n):
            total += f.write(text)
    return total


def decode(n: int, data: bytes) -> int:
    total = 0
    for i in range(n):
        total += len(data[i & 7 :].decode("latin-1"))
    return total


def encode(n: int, text: str) -> int:
    total = 0
    for i in range(n):
        total += len(text[i & 7 :].encode("latin-1"))
    return total


kind = sys.argv[1]
n = int(sys.argv[2])
line = "".join(chr(0xE0 + i % 32) if i % 8 == 7 else chr(0x61 + i % 26) for i in range(63))
text = (line + "\n") * 64
data = text.encode("latin-1")
d = tempfile.mkdtemp()
path = os.path.join(d, "latin1.txt")
with open(path, "wb") as g:
    g.write(data * 4)
start = perf_counter()
if kind == "latin1-read":
    result = file_read(n, path)
elif kind == "latin1-lines":
    result = file_lines(n, path)
elif kind == "latin1-write":
    result = file_write(n, text)
elif kind == "latin1-decode":
    result = decode(n, data)
elif kind == "latin1-encode":
    result = encode(n, text)
else:
    raise ValueError("unknown workload")
elapsed = perf_counter() - start
os.remove(path)
os.rmdir(d)
print(result, elapsed)
