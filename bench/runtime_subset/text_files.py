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


def text(mixed: bool) -> str:
    # 256 lines of 63 characters and "\n"; in mixed text, one character in eight is "é" or "€",
    # placed by a fixed linear congruential sequence, as accents fall irregularly in real text
    # (a period a branch predictor could learn would flatter code that branches on each byte)
    chars: list[str] = []
    x = 12345
    for i in range(256 * 63):
        x = (x * 1103515245 + 12345) % 2147483648
        if mixed and x >> 16 & 7 == 0:
            chars.append("é" if x >> 19 & 1 == 0 else "€")
        else:
            chars.append(chr(0x61 + i % 26))
        if i % 63 == 62:
            chars.append("\n")
    return "".join(chars)


kind = sys.argv[1]
n = int(sys.argv[2])
d = tempfile.mkdtemp()
path = os.path.join(d, "utf8.txt")
with open(path, "wb") as g:
    g.write(text(kind.endswith("-mixed")).encode("utf-8"))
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
