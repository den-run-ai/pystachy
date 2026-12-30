# The files that tempfile.NamedTemporaryFile() makes, binary and text, have mode 0600 (-rw-------),
# as CPython's _mkstemp_inner() makes them
import os
import subprocess
import tempfile

d = tempfile.mkdtemp()
with tempfile.NamedTemporaryFile(dir=d) as b, tempfile.NamedTemporaryFile('w', dir=d, suffix='.txt') as t:
    for f in (b.name, t.name):
        print(subprocess.check_output(['ls', '-l', f], text=True)[:10])
print(os.listdir(d))
os.rmdir(d)
