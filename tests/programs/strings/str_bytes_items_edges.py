# chr(), ord() and %c at their bounds, the items and slices of bytes, the byte slices that str
# slicing takes (all of a str is the str itself, a 1-character slice the cached one), and the
# order of strs that sorted() compares by their bytes
def show_chr(c: int) -> None:
    try:
        print(repr(chr(c)))
    except ValueError as error:
        print(type(error).__name__, error)


def show_ord(s: str) -> None:
    try:
        print(ord(s))
    except TypeError as error:
        print(type(error).__name__, error)


def show_pct_str(s: str) -> None:
    try:
        print(repr("%c" % s))
    except TypeError as error:
        print(type(error).__name__, error)


def show_pct_int(c: int) -> None:
    try:
        print(repr("%c" % c))
    except OverflowError as error:
        print(type(error).__name__, error)


def show_byte(b: bytes, i: int) -> None:
    try:
        print(b[i])
    except IndexError as error:
        print(type(error).__name__, error)


def show_part(b: bytes, lo: int, hi: int, st: int) -> None:
    try:
        print(b[lo:hi:st])
    except ValueError as error:
        print(type(error).__name__, error)


for c in [0, 65, 127, 128, 233, 255, 256, 8364, 128512, 1114111, -1, 1114112]:
    show_chr(c)
for s in ["a", "\x00", "é", "€", "😀", "\U0010ffff", "", "ab", "éé", "a😀b"]:
    show_ord(s)
for s in ["a", "é", "€", "😀", "", "ab", "é1"]:
    show_pct_str(s)
for c in [65, 127, 128, 233, 8364, 128512, 1114111, -1, 1114112]:
    show_pct_int(c)

data = b"\x00ab\xffcd"
for i in [0, 3, -1, -6, 6, -7]:
    show_byte(data, i)
for lo, hi, st in [(0, 6, 1), (1, 3, 1), (4, 1, 1), (0, 6, 2), (5, -7, -1), (-2, 0, -2), (2, 3, 1), (0, 6, 0)]:
    show_part(data, lo, hi, st)
print(data[:], data[3:], data[:-2], data[::-1], data[-100:100])

text = "hello, world"
print(text[:] is text, text[0:len(text)] is text, text[1:2] is text[1], text[3:3] == "", text[::-1])
print(text[::2], text[1::3], text[-1:-6:-2], text[100:], text[-100:3])
wide = "héllo wörld"
print(wide[1:4], wide[::2], wide[::-1], wide[-3:], wide[1:2] == "é")

words = ["b", "a", "ab", "", "é", "e", "aa", "a\x00", "€", "z"]
print(sorted(words), min(words), max(words))
print(sorted(words, reverse=True))
