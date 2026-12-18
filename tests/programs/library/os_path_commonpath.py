# os.path.splitdrive() and os.path.commonpath(), which are posixpath's in CPython: a POSIX path
# has no drive; the common path is by whole components, without the empty and the "." ones, of a
# list or a tuple of strs, with CPython's errors for no paths, mixed kinds and None
import os
import os.path
from os.path import commonpath, splitdrive

print(splitdrive("/a/b"), os.path.splitdrive("a"), os.path.splitdrive(""), os.path.splitdrive("c:/x"), os.path.splitdrive("//host/share/x"))
drive, rest = os.path.splitdrive(os.getcwd())
print(repr(drive), rest == os.getcwd())
print(list(map(os.path.splitdrive, ["a", "/b"])))
SETS: list[list[str]] = [["/a/b/c", "/a/b/d"], ["/a/b/c", "/a/b"], ["/a/b", "/a/bc"], ["/", "/"], ["/a", "/b"], ["a/b", "a/b/c"], ["a", "b"], ["", ""], [""],
                         ["a/./b", "a/b/./c"], ["a//b/", "a/b//c"], ["/a/../b", "/a/../c"], ["//a//b", "/a/b/c"], ["é/ü", "é/ü/x"], ["é/ü", "é/u"], ["abc"], ["/x/y/", "/x/y"],
                         ["./a", "a"], ["a/b/c", "a/b/c", "a/b"], ["a/b", "a/c", "a/b/d"], ["..", "../a"], ["/.", "/a"], ["a/b", "a/b"], ["a/b/c", "a"], ["///", "/"]]
for paths in SETS:
    print(paths, repr(os.path.commonpath(paths)))
print(repr(commonpath(("/usr/lib", "/usr/local"))), repr(os.path.commonpath(("a",))), repr(os.path.commonprefix(("/usr/lib", "/usr/local"))))
t: tuple[str, ...] = tuple(SETS[0])
print(repr(os.path.commonpath(t)), repr(os.path.commonprefix(t)))
none: list[str] = []
for bad in [none, ["/a", "b"], ["a", "/b"], ["", "/"]]:
    try:
        print(os.path.commonpath(bad))
    except ValueError as e:
        print("ValueError:", e)
f = os.path.commonpath
print(f(["x/y", "x/z"]))


def drive_of(p: str | None) -> str:
    return os.path.splitdrive(p)[0]


try:
    print(drive_of(None))
except TypeError as e:
    print("TypeError:", e)
print(repr(drive_of("a")))
kept = SETS[1]
print(os.path.commonpath(kept), kept)
