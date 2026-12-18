# os.fsdecode() and os.fsencode() of a str or bytes: the argument itself where it already has the
# result's type, else UTF-8 with surrogateescape, which gives undecodable bytes back (#2176)
import os
from os import fsdecode
import os as o


def show(b: bytes) -> None:
    s = os.fsdecode(b)
    print(repr(s), len(s), os.fsencode(s) == b, ascii(s))


show(b"abc")
show(b"")
show("né ü".encode())
show(b"ab\xff")
show(b"\x80\xfe/x")
show("日本".encode() + b"\xc3")
print(os.fsdecode("x"), os.fsencode(b"z"), os.fsencode("y"), fsdecode(b"q"), o.fsencode("w"))
s = "same"
b = b"same"
print(os.fsdecode(s) is s, os.fsencode(b) is b)
print(os.path.join("d", ".git", os.fsdecode(b"refs/heads/main")))
names = [os.fsdecode(n) for n in [b"a", b"b\xe9"]]
print(names, [os.fsencode(n) for n in names])


def opt(p: bytes | None) -> str:
    try:
        return os.fsdecode(p)
    except TypeError as e:
        return "TypeError: " + str(e)


def opt2(p: str | None) -> bytes:
    try:
        return os.fsencode(p)
    except TypeError as e:
        return ("TypeError: " + str(e)).encode()


print(opt(b"k"), opt(None), opt2("k"), opt2(None))
try:
    print("lone \udcff".encode("utf-8"))
except UnicodeEncodeError:
    print("UnicodeEncodeError")
print(os.fsencode("lone \udcff"), os.fsencode("é"))
try:
    os.fsencode("\ud800")
except UnicodeEncodeError:
    print("UnicodeEncodeError for a high surrogate")


def ref(head: bytes) -> str:
    # (as mypy.git reads .git/HEAD)
    if head.startswith(b"ref: "):
        return os.path.join(".git", os.fsdecode(head[5:]))
    return ""


print(ref(b"ref: refs/heads/main"), ref(b"0123") == "")
