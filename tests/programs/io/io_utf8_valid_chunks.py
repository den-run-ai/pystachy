# Valid UTF-8 read every way across CPython's 8,192-byte chunks, in each newline mode: characters
# of each length that end at a chunk's edge or cross it, \r\n split by it, a \r that ends it or the
# file, and text of several chunks. Checking the reads as CPython's decoder does (see
# io_utf8_decode_errors.py) leaves the text they give as it was
import os
import tempfile

d = tempfile.mkdtemp()
p = os.path.join(d, "t.txt")


def digest(s: str) -> int:
    h = 0
    for c in s:
        h = (h * 31 + ord(c)) % 1000000007
    return h


def every_way(data: bytes) -> None:
    with open(p, "wb") as w:
        w.write(data)
    for nl in [None, "", "\n", "\r", "\r\n"]:
        with open(p, encoding="utf-8", newline=nl) as f:
            whole = f.read()
        with open(p, encoding="utf-8", newline=nl) as f:
            got = [line for line in f]
        with open(p, encoding="utf-8", newline=nl) as f:
            parts: list[str] = []
            while True:
                s = f.read(4097)
                if s == "":
                    break
                parts.append(s)
        with open(p, encoding="utf-8", newline=nl) as f:
            first = f.readline()
            rest = f.read()
        with open(p, encoding="utf-8", newline=nl) as f:
            some = f.read(8191)
            more = f.readline()
            last = f.read()
        same = "".join(got) == whole and "".join(parts) == whole and first + rest == whole and some + more + last == whole
        print(repr(nl), len(whole), len(got), digest(whole), same)


a = b"a" * 8192
every_way(a[:8190] + "€".encode() + b"\n")  # (it crosses the first chunk's end)
every_way(a[:8189] + "€".encode() + b"z\n")  # (it ends the first chunk)
every_way(a[:8188] + "😀".encode() + b"\n")
every_way(a[:8191] + "😀".encode())  # (and ends the file)
every_way(a[:8191] + "é".encode())
every_way(a[:8191] + b"\r\nb\n")
every_way(a[:8191] + b"\rb\r")
every_way(a[:8191] + b"\r")
every_way(("é€😀x\r\n" * 2000).encode())
os.remove(p)
os.rmdir(d)
