"""A UTF-8 file's reads, which runtime.py's decoder now checks a chunk at a time: read() of a whole
file, iteration over its lines and read(n), of ASCII text and of text where one character in eight
takes two or three bytes. The files are made before timing."""
import os
import sys
import tempfile
from time import perf_counter


def file_read(n: int, path: str) -> int:
    total = 0
    for i in range(n):
        with open(path, encoding="utf-8") as f:
            total += len(f.read())
    return total


def file_lines(n: int, path: str) -> int:
    total = 0
    for i in range(n):
        with open(path, encoding="utf-8") as f:
            for line in f:
                total += len(line)
    return total


def file_read_n(n: int, path: str) -> int:
    total = 0
    for i in range(n):
        with open(path, encoding="utf-8") as f:
            while True:
                s = f.read(64)
                if s == "":
                    break
                total += len(s)
    return total


kind = sys.argv[1]
n = int(sys.argv[2])
mixed = kind.endswith("-mixed")
line = "".join(("é" if i % 16 == 7 else "€") if mixed and i % 8 == 7 else chr(0x61 + i % 26) for i in range(63))
d = tempfile.mkdtemp()
path = os.path.join(d, "utf8.txt")
with open(path, "wb") as g:
    g.write(((line + "\n") * 256).encode("utf-8"))
start = perf_counter()
if kind.startswith("utf8-read-n"):
    result = file_read_n(n, path)
elif kind.startswith("utf8-read"):
    result = file_read(n, path)
elif kind.startswith("utf8-lines"):
    result = file_lines(n, path)
else:
    raise ValueError("unknown workload")
elapsed = perf_counter() - start
os.remove(path)
os.rmdir(d)
print(result, elapsed)
