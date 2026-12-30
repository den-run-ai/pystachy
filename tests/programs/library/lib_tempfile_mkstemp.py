# tempfile.mkstemp() and mkdtemp() with their arguments (CPython's, for str arguments:
# lib/_pystachy_tempfile.py): where the name is and how it is made (the prefix, 8 of [a-z0-9_] and
# the suffix), an absolute name, a descriptor open for writing, fresh names and the error of a
# missing directory; the names themselves are random (their modes: lib_tempfile_mode.py)
import os
import tempfile
from tempfile import mkdtemp, mkstemp

chars = set("abcdefghijklmnopqrstuvwxyz0123456789_")


def shape(path: str, pre: str, suf: str) -> str:
    base = os.path.basename(path)
    middle = base[len(pre):len(base) - len(suf)]
    return " ".join([str(os.path.isabs(path)), str(base.startswith(pre)), str(base.endswith(suf)),
                     str(len(middle)), str(set(middle) <= chars)])


top = tempfile.mkdtemp()
fd, path = tempfile.mkstemp()
print(fd > 2, os.path.dirname(path) == tempfile.gettempdir(), shape(path, "tmp", ""))
print(os.write(fd, b"hello"), os.path.getsize(path))
os.close(fd)
with open(path) as f:
    print(f.read())
os.remove(path)

os.chdir(top)
os.mkdir("sub")
fd, path = mkstemp(".txt", "pre_", "sub/../sub", True)
print(os.path.dirname(path) == os.path.join(top, "sub"), shape(path, "pre_", ".txt"))
os.close(fd)
fd2, path2 = tempfile.mkstemp(suffix=".txt", prefix="pre_", dir="sub")
print(path2 != path, os.path.dirname(path2) == os.path.join(top, "sub"), shape(path2, "pre_", ".txt"))
os.close(fd2)
os.remove(path)
os.remove(path2)

d = tempfile.mkdtemp(suffix="_d", prefix="p", dir="sub")
print(os.path.dirname(d) == os.path.join(top, "sub"), shape(d, "p", "_d"), os.path.isdir(d))
os.rmdir(d)
d = mkdtemp(dir="sub/.")
print(os.path.dirname(d) == os.path.join(top, "sub"), shape(d, "tmp", ""))
os.rmdir(d)
d = mkdtemp()
print(os.path.dirname(d) == tempfile.gettempdir(), shape(d, "tmp", ""))
os.rmdir(d)

for call in ("mkstemp", "mkdtemp"):
    try:
        if call == "mkstemp":
            tempfile.mkstemp(dir="missing")
        else:
            tempfile.mkdtemp(dir="missing")
    except FileNotFoundError as e:
        text = str(e)  # ([Errno 2] No such file or directory: 'NAME', whose directory is missing)
        print(call, type(e).__name__, text[:text.index("'")], os.path.basename(os.path.dirname(text[text.index("'") + 1:-1])))
os.rmdir("sub")
os.chdir("/")
os.rmdir(top)
print(os.path.exists(top))
