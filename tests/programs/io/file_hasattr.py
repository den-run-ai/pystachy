# hasattr() of a literal name on a text file answers as CPython's TextIOWrapper does where
# Pystachy's file has the attribute, and False for names CPython's lacks; a binary file's is its
# class's (lib/_pystachy_bfile.py). (A name CPython has that Pystachy's file lacks is not
# supported: tests/errors/io/file_hasattr_unsupported.py.)
import os
import sys
import tempfile

path = os.path.join(tempfile.mkdtemp(), "out.txt")
with open(path, "w") as f:
    print(hasattr(f, "name"), hasattr(f, "mode"), hasattr(f, "closed"), hasattr(f, "write"))
    print(hasattr(f, "writelines"), hasattr(f, "flush"), hasattr(f, "fileno"), hasattr(f, "close"))
    print(hasattr(f, "__iter__"), hasattr(f, "__enter__"), hasattr(f, "__exit__"), hasattr(f, "__next__"))
    print(hasattr(f, "nope"), hasattr(f, "__len__"), hasattr(f, "append"), hasattr(f, "__class__"))
    f.write("x\n")
with open(path) as r:
    print(hasattr(r, "read"), hasattr(r, "readline"), hasattr(r, "readlines"), r.read() == "x\n")
print(hasattr(sys.stdout, "write"), hasattr(sys.stderr, "flush"), hasattr(sys.stdin, "readline"), hasattr(sys.stdout, "getvalue"))
with open(path, "rb") as g:
    print(hasattr(g, "name"), hasattr(g, "read"), hasattr(g, "encoding"))
os.remove(path)
