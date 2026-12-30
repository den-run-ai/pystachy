# tempfile.TemporaryFile() and tempfile.gettempdir() (Pystachy's lib/_pystachy_tempfile.py, which
# the compiler calls for the builtin tempfile): binary and text files that leave no name in their
# directory, their reads and writes, a with statement, and gettempdir(), an absolute directory
# where mkdtemp() makes its directories
import os
from tempfile import TemporaryFile, gettempdir, mkdtemp

d = mkdtemp()
print(os.path.dirname(d) == gettempdir(), os.path.isabs(gettempdir()), os.path.isdir(gettempdir()))
b = TemporaryFile()
print(os.listdir(d), b.write(b'abc'), b.seek(0), b.read(), b.mode, b.closed)
b.close()
print(b.closed)
with TemporaryFile('w+', suffix='.log') as t:
    print(t.write('text'), t.mode, os.listdir(d))
print(t.closed)
with TemporaryFile(dir=d, prefix='p', buffering=0) as r:
    print(r.write(b'12'), r.seek(1), r.read(), os.listdir(d))
try:
    TemporaryFile('rw', dir=d)
except ValueError as exc:
    print('ValueError', exc)
print(os.listdir(d))
os.rmdir(d)
