"""Temporary files: tempfile's TemporaryFile(), NamedTemporaryFile() and gettempdir(), for Pystachy.

CPython 3.13.16's Lib/tempfile.py makes a temporary file with _mkstemp_inner(): os.open() of
O_RDWR | O_CREAT | O_EXCL | O_NOFOLLOW with mode 0o600, named in its directory by the prefix ("tmp"),
8 of [a-z0-9_] and the suffix. NamedTemporaryFile() opens it with _io.open() and wraps the file in a
_TemporaryFileWrapper, which deletes it as it is closed; TemporaryFile() returns a file without a
name; _io.open() checks its mode and arguments before it calls the opener that makes the file and
gives its descriptor. Here the module makes the same checks first, then the file as mkstemp() makes
it (runtime.c's pys_open_excl), and the file object of that descriptor, with no second open by
name (pys_open_fd for a text mode, pys_bopen_fd for a binary one, in the classes CPython's open()
makes); TemporaryFile() deletes the name at once, as CPython does where the system has no
O_TMPFILE, and its name is the deleted file's, where CPython's is the descriptor.
The compiler makes a call of tempfile.TemporaryFile() or tempfile.NamedTemporaryFile() whose mode
is a literal, or which gives none, a call of temporary_binary(), temporary_text(), named_binary()
or named_text() (loader.py's tempfile_calls), a call of tempfile.gettempdir() one of
gettempdir(), one of tempfile.mkstemp() one of mkstemp(), and one of tempfile.mkdtemp() with
arguments one of mkdtemp() (without, it stays the builtin's); repr() names _TemporaryFileWrapper as
tempfile's. mkstemp() and mkdtemp() are CPython's, for str arguments: their names come from
os.urandom() (__pys_urandom), and mkstemp()'s file from runtime.c's pys_open_excl, the os.open()
of _mkstemp_inner() (__pys_tempfile_open). The __pys_* calls are compiler primitives, private to
this module. The docstrings are CPython's.
"""

import os
import tempfile as _builtin_tempfile
from _pystachy_bfile import BinaryIO, BufferedRandom, BufferedReader, BufferedWriter, FileIO

tempdir: str | None = None  # (tempfile.tempdir, as gettempdir() finds it)


def gettempdir() -> str:
    """Returns tempfile.tempdir as str."""
    # (CPython's _get_default_tempdir(): the first of $TMPDIR, $TEMP, $TMP, /tmp, /var/tmp, /usr/tmp
    # and the working directory where it can make a file, which runtime.c's pys_mkdtemp finds as
    # it makes a directory there, made absolute)
    global tempdir
    found = tempdir
    if found is None:
        made = _builtin_tempfile.mkdtemp()
        os.rmdir(made)
        found = os.path.dirname(made)
        tempdir = found
    return found


def _where(dir: str | None) -> str:
    # (_sanitize_params(): the directory of the file)
    return gettempdir() if dir is None else dir


def _check_binary(where: str, mode: str, buffering: int, encoding: str | None, errors: str | None,
                  newline: str | None) -> None:
    # (what _io.open(dir, mode, ..., opener=opener) of a binary mode checks before its opener makes
    # the file, with CPython's errors)
    __pys_tempfile_binary_check(where, mode, encoding, errors, newline, buffering)


def _open_binary(fd: int, name: str, mode: str, buffering: int, encoding: str | None, errors: str | None,
                 newline: str | None) -> BinaryIO:
    # (_io.open() of a binary mode, whose opener gives it fd: the class it makes for the mode and
    # buffering, of that descriptor, whatever is at the name by now)
    raw = __pys_tempfile_binary(fd, name, mode, encoding, errors, newline, buffering)
    if buffering == 0:
        return FileIO(raw, 4)
    if "+" in mode:
        return BufferedRandom(raw, 3)
    if "r" in mode:
        return BufferedReader(raw, 1)
    return BufferedWriter(raw, 2)


def _check_text(where: str, mode: str, buffering: int, encoding: str | None, errors: str | None,
                newline: str | None) -> None:
    # (as _check_binary() for a text mode: Pystachy's text files take no errors=, as they are UTF-8
    # and do not check decoding errors)
    if errors is not None:
        raise NotImplementedError("errors= of a text file is not supported")
    __pys_tempfile_text_check(where, mode, encoding, newline, buffering)


def _open_text(fd: int, name: str, mode: str, buffering: int, encoding: str | None, newline: str | None):
    # (_io.open() of a text mode, of the descriptor fd)
    return __pys_tempfile_text(fd, name, mode, encoding, newline, buffering)


def _remove(name: str) -> None:
    try:
        os.remove(name)
    except FileNotFoundError:
        pass


class _TemporaryFileWrapper:
    """Temporary file wrapper

    This class provides a wrapper around files opened for
    temporary use.  In particular, it seeks to automatically
    remove the file when it is no longer needed.
    """
    # (CPython's _TemporaryFileWrapper and _TemporaryFileCloser in one: the file, of a text or a
    # binary mode, and its name. The class is a template, specialized by its file's type, so that
    # its methods are those of a text or a binary file that CPython's __getattr__() finds, as many
    # as Pystachy's files have; type() of an object is a compile-time error)

    def __init__(self, file, name: str, delete: bool = True, delete_on_close: bool = True) -> None:
        self.file = file
        self.name = name
        self._delete = delete
        self._delete_on_close = delete_on_close
        self._close_called = False
        self._cleanup_called = False

    def _cleanup(self) -> None:
        # (_TemporaryFileCloser.cleanup())
        if not self._cleanup_called:
            self._cleanup_called = True
            try:
                if not self._close_called:
                    self._close_called = True
                    self.file.close()
            finally:
                if self._delete:
                    _remove(self.name)

    def close(self) -> None:
        """
        Close the temporary file, possibly deleting it.
        """
        if not self._close_called:
            self._close_called = True
            try:
                self.file.close()
            finally:
                if self._delete and self._delete_on_close:
                    self._cleanup()

    # The underlying __enter__ method returns the wrong object
    # (self.file) so override it to return the wrapper
    def __enter__(self):
        return self

    # Need to trap __exit__ as well to ensure the file gets
    # deleted when used in a with statement
    def __exit__(self, *args) -> None:
        self._cleanup()

    # iter() doesn't use __getattr__ to find the __iter__ method
    def __iter__(self):
        # Don't return iter(self.file), but yield from it to avoid closing
        # file as long as it's being used as iterator (see issue #23700).  We
        # can't use 'yield from' here because iter(file) returns the file
        # object itself, which has a close method, and thus the file would get
        # closed when the generator is finalized, due to PEP380 semantics.
        for line in self.file:
            yield line

    @property
    def closed(self) -> bool:
        return self.file.closed

    @property
    def mode(self) -> str:
        return self.file.mode

    def read(self, *args):
        return self.file.read(*args)

    def readline(self, *args):
        return self.file.readline(*args)

    def readlines(self, *args):
        return self.file.readlines(*args)

    def write(self, data):
        return self.file.write(data)

    def writelines(self, lines) -> None:
        self.file.writelines(lines)

    def flush(self) -> None:
        self.file.flush()

    def fileno(self) -> int:
        return self.file.fileno()

    def seek(self, *args) -> int:
        return self.file.seek(*args)

    def tell(self) -> int:
        return self.file.tell()

    def truncate(self, *args) -> int:
        return self.file.truncate(*args)

    def readable(self) -> bool:
        return self.file.readable()

    def writable(self) -> bool:
        return self.file.writable()

    def seekable(self) -> bool:
        return self.file.seekable()


def temporary_binary(mode: str = "w+b", buffering: int = -1, encoding: str | None = None,
                     newline: str | None = None, suffix: str | None = None, prefix: str | None = None,
                     dir: str | None = None, *, errors: str | None = None) -> BinaryIO:
    """Create and return a temporary file.
    Arguments:
    'prefix', 'suffix', 'dir' -- as for mkstemp.
    'mode' -- the mode argument to io.open (default "w+b").
    'buffering' -- the buffer size argument to io.open (default -1).
    'encoding' -- the encoding argument to io.open (default None)
    'newline' -- the newline argument to io.open (default None)
    'errors' -- the errors argument to io.open (default None)
    The file is created as mkstemp() would do it.

    Returns an object with a file-like interface.  The file has no
    name, and will cease to exist when it is closed.
    """
    where = _where(dir)
    _check_binary(where, mode, buffering, encoding, errors, newline)
    fd, name = mkstemp(suffix, prefix, where)
    try:
        return _open_binary(fd, name, mode, buffering, encoding, errors, newline)
    finally:
        _remove(name)


def temporary_text(mode: str, buffering: int = -1, encoding: str | None = None,
                   newline: str | None = None, suffix: str | None = None, prefix: str | None = None,
                   dir: str | None = None, *, errors: str | None = None):
    """Create and return a temporary file.
    Arguments:
    'prefix', 'suffix', 'dir' -- as for mkstemp.
    'mode' -- the mode argument to io.open (default "w+b").
    'buffering' -- the buffer size argument to io.open (default -1).
    'encoding' -- the encoding argument to io.open (default None)
    'newline' -- the newline argument to io.open (default None)
    'errors' -- the errors argument to io.open (default None)
    The file is created as mkstemp() would do it.

    Returns an object with a file-like interface.  The file has no
    name, and will cease to exist when it is closed.
    """
    where = _where(dir)
    _check_text(where, mode, buffering, encoding, errors, newline)
    fd, name = mkstemp(suffix, prefix, where)
    try:
        return _open_text(fd, name, mode, buffering, encoding, newline)
    finally:
        _remove(name)


def named_binary(mode: str = "w+b", buffering: int = -1, encoding: str | None = None,
                 newline: str | None = None, suffix: str | None = None, prefix: str | None = None,
                 dir: str | None = None, delete: bool = True, *, errors: str | None = None,
                 delete_on_close: bool = True):
    """Create and return a temporary file.
    Arguments:
    'prefix', 'suffix', 'dir' -- as for mkstemp.
    'mode' -- the mode argument to io.open (default "w+b").
    'buffering' -- the buffer size argument to io.open (default -1).
    'encoding' -- the encoding argument to io.open (default None)
    'newline' -- the newline argument to io.open (default None)
    'delete' -- whether the file is automatically deleted (default True).
    'delete_on_close' -- if 'delete', whether the file is deleted on close
       (default True) or otherwise either on context manager exit
       (if context manager was used) or on object finalization. .
    'errors' -- the errors argument to io.open (default None)
    The file is created as mkstemp() would do it.

    Returns an object with a file-like interface; the name of the file
    is accessible as its 'name' attribute.  The file will be automatically
    deleted when it is closed unless the 'delete' argument is set to False.

    On POSIX, NamedTemporaryFiles cannot be automatically deleted if
    the creating process is terminated abruptly with a SIGKILL signal.
    Windows can delete the file even in this case.
    """
    where = _where(dir)
    _check_binary(where, mode, buffering, encoding, errors, newline)
    fd, name = mkstemp(suffix, prefix, where)
    try:
        file = _open_binary(fd, name, mode, buffering, encoding, errors, newline)
    except BaseException:
        _remove(name)
        raise
    return _TemporaryFileWrapper(file, name, delete, delete_on_close)


def named_text(mode: str, buffering: int = -1, encoding: str | None = None,
               newline: str | None = None, suffix: str | None = None, prefix: str | None = None,
               dir: str | None = None, delete: bool = True, *, errors: str | None = None,
               delete_on_close: bool = True):
    """Create and return a temporary file.
    Arguments:
    'prefix', 'suffix', 'dir' -- as for mkstemp.
    'mode' -- the mode argument to io.open (default "w+b").
    'buffering' -- the buffer size argument to io.open (default -1).
    'encoding' -- the encoding argument to io.open (default None)
    'newline' -- the newline argument to io.open (default None)
    'delete' -- whether the file is automatically deleted (default True).
    'delete_on_close' -- if 'delete', whether the file is deleted on close
       (default True) or otherwise either on context manager exit
       (if context manager was used) or on object finalization. .
    'errors' -- the errors argument to io.open (default None)
    The file is created as mkstemp() would do it.

    Returns an object with a file-like interface; the name of the file
    is accessible as its 'name' attribute.  The file will be automatically
    deleted when it is closed unless the 'delete' argument is set to False.

    On POSIX, NamedTemporaryFiles cannot be automatically deleted if
    the creating process is terminated abruptly with a SIGKILL signal.
    Windows can delete the file even in this case.
    """
    where = _where(dir)
    _check_text(where, mode, buffering, encoding, errors, newline)
    fd, name = mkstemp(suffix, prefix, where)
    try:
        file = _open_text(fd, name, mode, buffering, encoding, newline)
    except BaseException:
        _remove(name)
        raise
    return _TemporaryFileWrapper(file, name, delete, delete_on_close)


# (mkstemp(), which makes the files above too, and mkdtemp() and their helper keep tempfile's TMP_MAX,
# 20, its characters and errno in their own code)


def _candidate_name() -> str:
    # (the next name of _RandomNameSequence, 8 of its characters, which CPython draws with a
    # random.Random() seeded from os.urandom(): here each from a byte of os.urandom() below 222, the
    # largest multiple of 37, so that each of the 37 is as likely)
    characters = "abcdefghijklmnopqrstuvwxyz0123456789_"
    name = ""
    while len(name) < 8:
        for b in __pys_urandom(8 - len(name)):
            if b < 222:
                name += characters[b % 37]
    return name


def mkstemp(suffix: str | None = None, prefix: str | None = None, dir: str | None = None,
            text: bool = False) -> tuple[int, str]:
    """User-callable function to create and return a unique temporary
    file.  The return value is a pair (fd, name) where fd is the
    file descriptor returned by os.open, and name is the filename.

    If 'suffix' is not None, the file name will end with that suffix,
    otherwise there will be no suffix.

    If 'prefix' is not None, the file name will begin with that prefix,
    otherwise a default prefix is used.

    If 'dir' is not None, the file will be created in that directory,
    otherwise a default directory is used.

    If 'text' is specified and true, the file is opened in text
    mode.  Else (the default) the file is opened in binary mode.

    If any of 'suffix', 'prefix' and 'dir' are not None, they must be the
    same type.  If they are bytes, the returned name will be bytes; str
    otherwise.

    The file is readable and writable only by the creating user ID.
    If the operating system uses permission bits to indicate whether a
    file is executable, the file is executable by no one. The file
    descriptor is not inherited by children of this process.

    Caller is responsible for deleting the file when done with it.
    """
    # (_sanitize_params() and _mkstemp_inner(), for str arguments; text changes no flag here, as
    # O_BINARY is 0 on POSIX)
    pre = "tmp" if prefix is None else prefix
    suf = "" if suffix is None else suffix
    import errno
    where = os.path.abspath(gettempdir() if dir is None else dir)
    for seq in range(20):  # (TMP_MAX)
        file = os.path.join(where, pre + _candidate_name() + suf)
        fd = __pys_tempfile_open(file)
        if fd >= 0:
            return fd, file
    raise FileExistsError(errno.EEXIST, "No usable temporary file name found")


def mkdtemp(suffix: str | None = None, prefix: str | None = None, dir: str | None = None) -> str:
    """User-callable function to create and return a unique temporary
    directory.  The return value is the pathname of the directory.

    Arguments are as for mkstemp, except that the 'text' argument is
    not accepted.

    The directory is readable, writable, and searchable only by the
    creating user.

    Caller is responsible for deleting the directory when done with it.
    """
    # (_sanitize_params() for str arguments, and CPython's loop, but the PermissionError that it
    # retries on Windows alone)
    pre = "tmp" if prefix is None else prefix
    suf = "" if suffix is None else suffix
    import errno
    where = gettempdir() if dir is None else dir
    for seq in range(20):  # (TMP_MAX)
        file = os.path.join(where, pre + _candidate_name() + suf)
        try:
            os.mkdir(file, 0o700)
        except FileExistsError:
            continue    # try again
        return os.path.abspath(file)
    raise FileExistsError(errno.EEXIST, "No usable temporary directory name found")
