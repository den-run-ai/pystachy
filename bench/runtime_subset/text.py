"""Code-point items, slices, searches and iteration of strs, and min()/max() of a list, which moved
to runtime.py. Inputs are built before timing."""
import sys
from time import perf_counter


def items(n: int, s: str) -> int:
    # s[i] of an ASCII str: its byte
    total = 0
    for i in range(n):
        total += len(s[i & 63])
    return total


def wide_items(n: int, s: str) -> int:
    # s[i] of a str with characters of 2 and 3 bytes, near the last index reached (the hint)
    total = 0
    for i in range(n):
        total += ord(s[i & 63])
    return total


def wide_slices(n: int, s: str) -> int:
    # s[a:a + 6] of that str
    total = 0
    for i in range(n):
        a = i & 31
        total += len(s[a:a + 6])
    return total


def wide_find(n: int, s: str) -> int:
    # s.find(c, a): a search from a code point, and its result as one
    total = 0
    for i in range(n):
        total += s.find("é", i & 31)
    return total


def wide_iter(n: int, s: str) -> int:
    # for c in s: the byte cursor of each character
    total = 0
    for _ in range(n):
        for c in s:
            total += len(c)
    return total


def maxima(n: int, words: list[str]) -> int:
    # max() of 64 strs
    total = 0
    for _ in range(n):
        total += len(max(words))
    return total


kind = sys.argv[1]
n = int(sys.argv[2])
text = ""
for i in range(64):
    text += chr(97 + i * 7 % 26)
wide = ""
for i in range(64):
    wide += chr(97 + i % 26) if i % 3 != 0 else chr(224 + i % 20) if i % 2 == 0 else chr(8364 + i % 7)
words: list[str] = []
for i in range(64):
    words.append("w" + str(i * 37 % 64) + "x" * (i % 5))
start = perf_counter()
if kind == "text-item":
    result = items(n, text)
elif kind == "text-wide-item":
    result = wide_items(n, wide)
elif kind == "text-wide-slice":
    result = wide_slices(n, wide)
elif kind == "text-wide-find":
    result = wide_find(n, wide)
elif kind == "text-wide-iter":
    result = wide_iter(n, wide)
elif kind == "list-max-str":
    result = maxima(n, words)
else:
    raise ValueError("unknown workload")
elapsed = perf_counter() - start
print(result, elapsed)
