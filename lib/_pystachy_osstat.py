"""os.stat(), os.lstat() and their os.stat_result, for Pystachy.

Pystachy's builtin os module has no stat() or lstat() (docs/language/modules.md). The compiler makes a
call of os.stat() or os.lstat() (also through from os import stat) a call of this module's function
(loader.py's os_stat_calls). runtime.c's pys_stat_fields reads the path's struct stat, which
stat_result holds as CPython's does on Linux: its ten items, st_mode to st_ctime with the times in
whole seconds; its attributes, the times also as floats (seconds plus nanoseconds times 1e-9, as
CPython computes them) and in nanoseconds, with st_blksize, st_blocks and st_rdev; and its repr,
which names it as os's. Programs do not import this module. The docstrings are CPython's; the
__pys_stat_fields call is a compiler primitive, private to this module.
"""

class stat_result:
    """stat_result: Result from stat, fstat, or lstat.

This object may be accessed either as a tuple of
  (mode, ino, dev, nlink, uid, gid, size, atime, mtime, ctime)
or via the attributes st_mode, st_ino, st_dev, st_nlink, and so on.

Posix/windows: If your platform supports st_blksize, st_blocks, st_rdev,
or st_flags, they are available as attributes only.

See os.stat for more information."""

    def __init__(self, f: list[int]):
        self.st_mode = f[0]
        self.st_ino = f[1]
        self.st_dev = f[2]
        self.st_nlink = f[3]
        self.st_uid = f[4]
        self.st_gid = f[5]
        self.st_size = f[6]
        self.st_atime = f[7] + f[8] * 1e-9  # (CPython's fill_time(): sec + nsec * 1e-9)
        self.st_mtime = f[9] + f[10] * 1e-9
        self.st_ctime = f[11] + f[12] * 1e-9
        self.st_atime_ns = f[7] * 1000000000 + f[8]
        self.st_mtime_ns = f[9] * 1000000000 + f[10]
        self.st_ctime_ns = f[11] * 1000000000 + f[12]
        self.st_blksize = f[13]
        self.st_blocks = f[14]
        self.st_rdev = f[15]
        # (the items, a tuple as CPython's struct sequence is: the times in whole seconds)
        self._items = tuple([f[0], f[1], f[2], f[3], f[4], f[5], f[6], f[7], f[9], f[11]])

    def __len__(self) -> int:
        return 10

    def __getitem__(self, i: int) -> int:
        return self._items[i]

    def __iter__(self):
        return iter(self._items)

    def __eq__(self, other: "stat_result") -> bool:
        return self._items == other._items

    def __hash__(self) -> int:
        return hash(self._items)

    def __repr__(self) -> str:
        t = self._items
        return (f"os.stat_result(st_mode={t[0]}, st_ino={t[1]}, st_dev={t[2]}, st_nlink={t[3]}, st_uid={t[4]}, "
                f"st_gid={t[5]}, st_size={t[6]}, st_atime={t[7]}, st_mtime={t[8]}, st_ctime={t[9]})")


def _path(path) -> str:
    # (os.fspath(path) of a str or of an object with __fspath__(), which Pystachy's builtin takes as
    # a str alone)
    if isinstance(path, str):
        return path
    return path.__fspath__()


def stat(path, *, follow_symlinks: bool = True) -> stat_result:
    """Perform a stat system call on the given path.

  path
    Path to be examined; can be string, bytes, a path-like object or
    open-file-descriptor int.
  dir_fd
    If not None, it should be a file descriptor open to a directory,
    and path should be a relative string; path will then be relative to
    that directory.
  follow_symlinks
    If False, and the last element of the path is a symbolic link,
    stat will examine the symbolic link itself instead of the file
    the link points to.

dir_fd and follow_symlinks may not be implemented
  on your platform.  If they are unavailable, using them will raise a
  NotImplementedError.

It's an error to use dir_fd or follow_symlinks when specifying path as
  an open file descriptor."""
    # (a path, a str or an os.PathLike object's __fspath__(); neither dir_fd, which the compiler
    # leaves to the builtin os, nor a descriptor or bytes)
    return stat_result(__pys_stat_fields(_path(path), 1 if follow_symlinks else 0))


def lstat(path) -> stat_result:
    """Perform a stat system call on the given path, without following symbolic links.

Like stat(), but do not follow symbolic links.
Equivalent to stat(path, follow_symlinks=False)."""
    return stat_result(__pys_stat_fields(_path(path), 0))
