import tempfile, os
d = tempfile.mkdtemp(prefix="pre_", suffix="_suf")
b = os.path.basename(d)
print(b.startswith("pre_"), b.endswith("_suf"), os.path.isdir(d))
os.rmdir(d)
