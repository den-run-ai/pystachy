import tempfile, os
print(tempfile.gettempprefix())
f = tempfile.NamedTemporaryFile(mode="w", prefix="zz_", delete=False)
f.write("keep")
name = f.name
f.close()
with open(name) as fh:
    print(fh.read(), os.path.basename(name).startswith("zz_"))
os.remove(name)
