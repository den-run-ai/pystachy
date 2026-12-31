# Documented deviation: Pystachy's tempfile.mkdtemp() (a compiler builtin) looks for the temporary
# directory at each call, and gettempdir() keeps the directory it finds at its first call, where
# CPython's mkdtemp() and gettempdir() keep the one the first of them finds (tempfile.tempdir). So
# after $TMPDIR changes, gettempdir() finds the new directory if mkdtemp() alone ran before:
# CPython prints False twice
import os
import tempfile

d = tempfile.mkdtemp()
os.environ['TMPDIR'] = d
print(tempfile.gettempdir() == d, os.path.dirname(tempfile.mkdtemp()) == d)
for name in os.listdir(d):
    os.rmdir(os.path.join(d, name))
os.rmdir(d)
