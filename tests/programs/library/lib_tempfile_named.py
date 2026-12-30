# tempfile.NamedTemporaryFile() (Pystachy's lib/_pystachy_tempfile.py, which the compiler calls for
# the builtin tempfile): binary and text files, named in gettempdir() or dir by the prefix ("tmp"),
# 8 characters and the suffix; reads, writes, seek(), tell(), iteration and the file's methods
# through the wrapper; deletion on close(), at the end of a with statement (also after an
# exception), with delete=False and with delete_on_close=False; buffering=0; and the errors of a
# bad mode, of an encoding for a binary mode and of a missing directory, which leave no file
import os
import tempfile
import tempfile as tf
from tempfile import NamedTemporaryFile as Named

d = tempfile.mkdtemp()
f = tempfile.NamedTemporaryFile(dir=d, prefix='x', suffix='.bin')
base = os.path.basename(f.name)
print(os.path.dirname(f.name) == d, base[0], len(base), base.endswith('.bin'), os.path.exists(f.name))
print(f.write(b'one\ntwo\n'), f.tell(), f.seek(0), f.readline(), f.read(), f.seek(0), [line for line in f])
print(f.mode, f.closed, f.readable(), f.writable(), f.seekable(), f.fileno() > 2)
f.close()
print(f.closed, os.path.exists(f.name))
g = tempfile.NamedTemporaryFile()
print(os.path.dirname(g.name) == tempfile.gettempdir(), os.path.basename(g.name)[:3], len(os.path.basename(g.name)))
g.close()

with tf.NamedTemporaryFile('w+', dir=d, suffix='.txt') as t:
    t.write('text\n')
    t.writelines(['more\n'])
    t.flush()
    with open(t.name) as again:
        print(again.read().split(), t.mode, t.closed)
print(t.closed, os.path.exists(t.name))
try:
    with Named(dir=d) as e:
        raise KeyError('inside')
except KeyError as exc:
    print('KeyError', exc, os.path.exists(e.name))

k = Named(dir=d, delete=False)
k.write(b'kept')
k.close()
print(os.path.exists(k.name), open(k.name, 'rb').read())
os.remove(k.name)
c = Named(dir=d, delete_on_close=False)
c.close()
print(c.closed, os.path.exists(c.name))
os.remove(c.name)
with Named(dir=d, delete_on_close=False) as w:
    w.close()
    print(os.path.exists(w.name))
print(os.path.exists(w.name))

raw = tempfile.NamedTemporaryFile('w+b', 0, dir=d)
print(raw.write(b'xy'), raw.seek(0), raw.read(1), raw.truncate(1), raw.tell())
raw.close()
ro = tempfile.NamedTemporaryFile('rb', dir=d)
print(ro.read(), ro.mode)
ro.close()
try:
    tempfile.NamedTemporaryFile('q', dir=d)
except ValueError as exc:
    print('ValueError', exc)
try:
    tempfile.NamedTemporaryFile('w+b', encoding='utf-8', dir=d)
except ValueError as exc:
    print('ValueError', exc)
try:
    tempfile.NamedTemporaryFile(dir=os.path.join(d, 'missing'))
except FileNotFoundError as exc:
    print('FileNotFoundError', str(exc).startswith('[Errno 2] No such file or directory: '))
print(os.listdir(d))
os.rmdir(d)
