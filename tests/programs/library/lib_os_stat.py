# os.stat() and os.lstat() (lib/_pystachy_osstat.py): a file's size and kind, the times as ints,
# floats and nanoseconds agreeing with each other and with os.path.getmtime(), the ten items by
# index and by stat.ST_*, iteration, the repr's fields, a directory, a os.PathLike path, the
# module's other import forms, the error of a missing path, and os.stat_result as a class, in the
# annotations of fields, parameters, results and variables (through os, another name of it and from
# os import) and in isinstance() and issubclass(); never values that vary by run
import os
import os as o
import os.path
import re
import stat
import tempfile
from os import lstat as lst
from os import stat as st
from os import stat_result
from pathlib import Path
from typing import Optional

d = tempfile.mkdtemp()
name = os.path.join(d, "f.txt")
with open(name, "w") as f:
    f.write("hello")
r = os.stat(name)
print(r.st_size, stat.S_ISREG(r.st_mode), stat.S_ISDIR(r.st_mode), stat.S_ISLNK(r.st_mode), r.st_nlink)
print(type(r), type(r).__name__, type(r.st_mtime).__name__, type(r.st_mtime_ns).__name__, type(r[8]).__name__)
print(r.st_mtime == os.path.getmtime(name), r.st_ctime == os.path.getctime(name), r.st_size == os.path.getsize(name))
print(r.st_mtime_ns // 1000000000 == r[8], r[stat.ST_MTIME] == r[8], int(r.st_mtime) - r[8] in (0, 1))
print(r.st_atime_ns // 1000000000 == r[7], r.st_ctime_ns // 1000000000 == r[9])
print(len(r), r[stat.ST_SIZE], r[-4] == r[6], r[0] == r.st_mode, r[1] == r.st_ino, r[2] == r.st_dev, r[4] == r.st_uid, r[5] == r.st_gid)
items = list(r)
print(len(items), items[6], [x == y for x, y in zip(items, [r[i] for i in range(10)])].count(True))
print(re.findall(r"(st_\w+)=", repr(r)), repr(r).startswith("os.stat_result("))
print(r == os.stat(name), hash(r) == hash(os.stat(name)), r.st_blocks >= 0, r.st_blksize >= 0, r.st_rdev == 0)
print(os.lstat(name).st_size, st(name).st_size, lst(name).st_size, os.stat(Path(name)).st_size, os.stat(path=name).st_size)
print(os.stat(name, follow_symlinks=False).st_size, os.stat(name, follow_symlinks=True) == r)
dr = os.stat(d)
print(stat.S_ISDIR(dr.st_mode), stat.S_ISREG(dr.st_mode), dr.st_nlink >= 2)
try:
    os.stat(os.path.join(d, "missing.txt"))
except FileNotFoundError as e:
    print(type(e).__name__, str(e).replace(d, "DIR"))
try:
    os.lstat(os.path.join(d, "missing.txt"))
except FileNotFoundError as e:
    print(type(e).__name__, str(e).replace(d, "DIR"))
try:
    os.stat("a\0b")
except ValueError as e:
    print("ValueError:", e)


class Seen:
    def __init__(self) -> None:
        self.results: dict[str, os.stat_result] = {}
        self.last: Optional[o.stat_result] = None

    def get(self, p: str) -> os.stat_result:
        got = os.stat(p)
        self.results[p] = got
        self.last = got
        return got


def size_of(res: stat_result) -> int:
    return res.st_size


seen = Seen()
got = seen.get(name)
none: os.stat_result | None = None
print(size_of(got), seen.last is got, len(seen.results), none is None, isinstance(got, os.stat_result),
      isinstance(got, (int, stat_result)), issubclass(type(got), o.stat_result), isinstance(5, os.stat_result))
os.remove(name)
os.rmdir(d)
