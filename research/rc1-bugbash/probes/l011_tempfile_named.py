import tempfile, os
with tempfile.NamedTemporaryFile("w+", suffix=".txt", delete=True) as f:
    f.write("hello")
    f.seek(0)
    print(f.read(), f.name.endswith(".txt"))
print(os.path.isdir(tempfile.gettempdir()))
