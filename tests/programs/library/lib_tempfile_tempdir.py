# tempfile.TemporaryDirectory (lib/_pystachy_tempdir.py): its name, made as mkdtemp() makes it
# (suffix, prefix, dir), the with statement's value; the directory and what it holds removed at the
# end of the with statement, also when its body raises, and by cleanup(), which a second call or a
# directory already gone makes no error; delete=False keeps it past the with statement; repr(),
# its type's name, and from tempfile import TemporaryDirectory, as CPython does
import os
import tempfile
from tempfile import TemporaryDirectory as TD

base = tempfile.mkdtemp()
with tempfile.TemporaryDirectory() as d:
    sub = os.path.join(d, "sub")
    os.mkdir(sub)
    with open(os.path.join(sub, "f.txt"), "w") as f:
        f.write("x")
    print(isinstance(d, str), os.path.isdir(d), os.path.isabs(d), sorted(os.listdir(d)))
print(os.path.exists(d))

try:
    with TD(dir=base) as d2:
        with open(os.path.join(d2, "g.txt"), "w") as f:
            f.write("y")
        raise ValueError("body")
except ValueError as e:
    print("ValueError", e, os.path.exists(d2), os.path.dirname(d2) == base)

t = tempfile.TemporaryDirectory(suffix="_s", prefix="p_", dir=base)
name = os.path.basename(t.name)
print(name.startswith("p_"), name.endswith("_s"), len(name), repr(t) == "<TemporaryDirectory " + repr(t.name) + ">")
print(type(t).__name__, os.path.isdir(t.name))
t.cleanup()
print(os.path.exists(t.name))
t.cleanup()

k = tempfile.TemporaryDirectory(dir=base, delete=False)
with k as kept:
    print(kept == k.name)
print(os.path.isdir(kept))
k.cleanup()
print(os.path.exists(kept))

with tempfile.TemporaryDirectory(dir=base, ignore_cleanup_errors=True) as gone:
    os.rmdir(gone)
print(os.path.exists(gone), os.listdir(base))
os.rmdir(base)
