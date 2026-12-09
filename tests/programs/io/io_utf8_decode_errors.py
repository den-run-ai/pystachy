# A UTF-8 text file's reads raise CPython's UnicodeDecodeError where its do. CPython's
# TextIOWrapper decodes a chunk of 8,192 bytes at a time (a read(n) takes more where it wants
# more characters than that), so the error comes when a read first wants a character of the
# chunk, and its position counts from the chunk's first byte, or from the bytes of a character
# the chunk before ended without completing. read() to the end decodes what is left at once.
# Positions count the bytes before newline translation. After an error the reads go on after
# the chunk
import os
import tempfile

d = tempfile.mkdtemp()
p = os.path.join(d, "t.txt")


def make(data: bytes) -> None:
    with open(p, "wb") as w:
        w.write(data)


def read_all(newline: str | None) -> None:
    try:
        with open(p, newline=newline) as f:
            print(len(f.read()))
    except UnicodeDecodeError as e:
        print(e)
        print(len(repr(e)))


def lines(newline: str | None) -> None:
    n = 0
    try:
        with open(p, encoding="utf-8", newline=newline) as f:
            for line in f:
                n += 1
        print("lines", n)
    except UnicodeDecodeError as e:
        print("lines", n, "then", e)
        print(len(repr(e)))


make(b"ab\xffcd\n")
with open(p) as f:
    try:
        f.read()
    except UnicodeDecodeError as e:
        print(repr(e))
read_all(None)
lines(None)
make(b"abc\n\xe2\x82")
lines(None)
read_all(None)
make(b"abc\xe2\x82def\n")
with open(p) as f:
    try:
        f.readline()
    except UnicodeDecodeError as e:
        print(repr(e))
make(b"a\r\nb\r\n\xff")
read_all(None)
read_all("")
read_all("\r\n")

# the error is in the second chunk: 81 lines of the first come first
x = b"x" * 99 + b"\n"
make(x * 100 + b"ab\xffcd\n" + b"tail\n")
lines(None)
lines("\n")
read_all(None)
with open(p) as f:
    print(len(f.readline()))
    try:
        f.read()
    except UnicodeDecodeError as e:
        print(e)
with open(p) as f:
    print(len(f.read(5000)))
    try:
        f.read(5000)
    except UnicodeDecodeError as e:
        print(e)

# a character the first chunk ends without completing begins the second's bytes
make(b"a" * 8191 + "€".encode() + b"\xff")
lines(None)
read_all(None)
make(b"a" * 8190 + "€".encode() + b"ok\n\xe2\x82")
lines(None)

# a \r that ends the first chunk waits for the second, with newline None or ""
for nl in [None, "", "\n", "\r"]:
    make(b"a" * 8191 + b"\r" + b"\xff")
    lines(nl)
    make(b"a" * 8191 + b"\r" + b"\n\xff")
    lines(nl)

# read(n) reads past 8,192 bytes where it wants more characters than the first chunk had
make("€".encode() * 5666 + b"ab\xffcd")
with open(p) as f:
    try:
        print(len(f.read(6000)))
    except UnicodeDecodeError as e:
        print(e)
with open(p) as f:
    print(len(f.read(2000)))
    try:
        print(len(f.read(2000)))
        print(len(f.read(2000)))
    except UnicodeDecodeError as e:
        print(e)

# after an error, reads go on after the chunk that failed
y = b"y" * 99 + b"\n"
make(x * 100 + b"ab\xffcd\n" + y * 100)
with open(p) as f:
    n = 0
    try:
        for line in f:
            n += 1
    except UnicodeDecodeError as e:
        print(n, e)
    rest = f.readline()
    print(len(rest), rest[:3])
    print(len(f.readlines()))
    print(repr(f.read()))

# a file that ends within a character at the first chunk's end: the second chunk, empty, ends the
# file, where the bytes that waited raise; a read(n) that the first chunk satisfies does not
for k in [1, 2, 3]:
    make(b"a" * (8192 - k) + "😀".encode()[:k])
    lines(None)
    read_all(None)
    with open(p) as f:
        print(len(f.read(8192 - k)))
        try:
            print(len(f.read(10)))
        except UnicodeDecodeError as e:
            print(e)
    with open(p) as f:
        print(len(f.read(4000)))
        try:
            print(len(f.read()))
        except UnicodeDecodeError as e:
            print(e)
make(b"a" * 8190 + "é".encode() + b"\xe2\x82")
lines(None)
read_all(None)

# valid characters of every length, across chunks, read every way
make(("é€😀x\r\n" * 3000).encode())
with open(p) as f:
    print(sum(len(line) for line in f))
with open(p) as f:
    t = 0
    while True:
        s = f.read(7)
        if s == "":
            break
        t += len(s)
    print(t)
with open(p, newline="") as f:
    print(len(f.read()), len(f.readline()))
with open(p) as f:
    print(len(f.read(10000)), len(f.readline()), len(f.read()))
os.remove(p)
os.rmdir(d)
