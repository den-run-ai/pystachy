# The files that tempfile.NamedTemporaryFile() makes, binary and text, and mkstemp()'s have mode
# 0600 (-rw-------), as CPython's _mkstemp_inner() makes them, and mkdtemp(dir=...)'s directory 0700
import os
import subprocess
import tempfile

d = tempfile.mkdtemp()
with tempfile.NamedTemporaryFile(dir=d) as b, tempfile.NamedTemporaryFile('w', dir=d, suffix='.txt') as t:
    for f in (b.name, t.name):
        print(subprocess.check_output(['ls', '-l', f], text=True)[:10])
fd, name = tempfile.mkstemp(dir=d)
os.close(fd)
print(subprocess.check_output(['ls', '-l', name], text=True)[:10])
os.remove(name)
m = tempfile.mkdtemp(dir=d)
print(subprocess.check_output(['ls', '-ld', m], text=True)[:10])
os.rmdir(m)
print(os.listdir(d))
os.rmdir(d)
