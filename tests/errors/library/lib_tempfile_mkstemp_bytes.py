# error: expected str | None, got bytes
# tempfile.mkstemp() of bytes arguments, whose name CPython gives as bytes (it prints bytes): the
# module's mkstemp() and mkdtemp() take str arguments (lib/_pystachy_tempfile.py)
import os
import tempfile

fd, name = tempfile.mkstemp(dir=b".")
print(type(name).__name__)
os.close(fd)
os.remove(name)
