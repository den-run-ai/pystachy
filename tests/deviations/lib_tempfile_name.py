# Documented deviation: the file that Pystachy's tempfile.TemporaryFile() returns is named by the
# file it made and deleted at once (an absolute path, as NamedTemporaryFile()'s), where CPython's,
# opened by its descriptor, is named by the descriptor (an int): CPython prints int and False
import os
import tempfile

with tempfile.TemporaryFile() as f:
    print(type(f.name).__name__, os.path.isabs(str(f.name)))
