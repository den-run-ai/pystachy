"""Byte slices of strs and bytes, ord(), and the order and equality of strs, which moved to
runtime.py. Inputs are built before timing."""
import sys
from time import perf_counter


def slices(n: int, s: str) -> int:
    # s[a:a + 6] of an ASCII str: the code-point slice takes its bytes' slice
    total = 0
    for i in range(n):
        a = i & 31
        total += len(s[a:a + 6])
    return total


def slices_step(n: int, s: str) -> int:
    # s[a::3] of an ASCII str
    total = 0
    for i in range(n):
        total += len(s[i & 15::3])
    return total


def ords(n: int, s: str) -> int:
    # ord() of one character, ASCII or not
    total = 0
    for i in range(n):
        total += ord(s[i & 31])
    return total


def bytes_items(n: int, b: bytes) -> int:
    # b[i] and b[a:a + 4] of a bytes object
    total = 0
    for i in range(n):
        a = i & 63
        total += b[a] + len(b[a:a + 4])
    return total


def sorts(n: int, words: list[str]) -> int:
    # sorted() of 64 strs, which compares them by their bytes
    total = 0
    for i in range(n):
        total += len(sorted(words)[i & 63])
    return total


def searches(n: int, words: list[str], probes: list[str]) -> int:
    # x in a list of 64 strs: each item's equality
    total = 0
    for i in range(n):
        if probes[i & 15] in words:
            total += 1
    return total


kind = sys.argv[1]
n = int(sys.argv[2])
text = ""
for i in range(64):
    text += chr(97 + i * 7 % 26)
mixed = ""
for i in range(32):
    mixed += chr(97 + i % 26) if i % 3 != 0 else chr(224 + i % 20)
data = bytes(range(128))
words: list[str] = []
for i in range(64):
    words.append("w" + str(i * 37 % 64) + "x" * (i % 5))
probes: list[str] = []
for i in range(16):
    probes.append("w" + str(i * 9) + "x" * (i % 5) if i % 2 == 0 else "q" + str(i))
start = perf_counter()
if kind == "str-slice":
    result = slices(n, text)
elif kind == "str-slice-step":
    result = slices_step(n, text)
elif kind == "str-ord":
    result = ords(n, mixed)
elif kind == "bytes-items":
    result = bytes_items(n, data)
elif kind == "str-sort":
    result = sorts(n, words)
elif kind == "str-in-list":
    result = searches(n, words, probes)
else:
    raise ValueError("unknown workload")
elapsed = perf_counter() - start
print(result, elapsed)
