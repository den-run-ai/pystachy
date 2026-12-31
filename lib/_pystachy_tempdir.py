"""tempfile's TemporaryDirectory, for Pystachy.

CPython 3.13.16's Lib/tempfile.py makes the directory with mkdtemp() and removes it with
shutil.rmtree() as the object is cleaned up: at the end of a with statement (also when its body
raises), by cleanup(), or by a weakref.finalize() when the object is collected. Here the class
makes it with lib/_pystachy_tempfile.py's mkdtemp() and removes it with lib/shutil.py's rmtree(), at
the end of a with statement and by cleanup(); there is no finalizer, so a dropped object keeps its
directory, and CPython's retry of a removal that fails for its permissions (onexc, which resets
them) is not made. The compiler makes a call of tempfile.TemporaryDirectory() a call of this class
(loader.py's tempfile_calls), and loads this module only for such a call; repr() names the class
as tempfile's. The docstring is CPython's.
"""

import os
import shutil
from _pystachy_tempfile import mkdtemp


class TemporaryDirectory:
    """Create and return a temporary directory.  This has the same
    behavior as mkdtemp but can be used as a context manager.  For
    example:

        with TemporaryDirectory() as tmpdir:
            ...

    Upon exiting the context, the directory and everything contained
    in it are removed (unless delete=False is passed or an exception
    is raised during cleanup and ignore_cleanup_errors is not True).

    Optional Arguments:
        suffix - A str suffix for the directory name.  (see mkdtemp)
        prefix - A str prefix for the directory name.  (see mkdtemp)
        dir - A directory to create this temp dir in.  (see mkdtemp)
        ignore_cleanup_errors - False; ignore exceptions during cleanup?
        delete - True; whether the directory is automatically deleted.
    """

    def __init__(self, suffix: str | None = None, prefix: str | None = None, dir: str | None = None,
                 ignore_cleanup_errors: bool = False, *, delete: bool = True) -> None:
        self.name = mkdtemp(suffix, prefix, dir)
        self._ignore_cleanup_errors = ignore_cleanup_errors
        self._delete = delete

    def __repr__(self) -> str:
        return f"<TemporaryDirectory {self.name!r}>"

    def __enter__(self) -> str:
        return self.name

    def __exit__(self, *args) -> None:
        if self._delete:
            self.cleanup()

    def cleanup(self) -> None:
        # (CPython's: its finalizer's detach() or the directory's existence; a directory already
        # gone is no error, as its onexc passes FileNotFoundError)
        if os.path.exists(self.name):
            shutil.rmtree(self.name, ignore_errors=self._ignore_cleanup_errors)
