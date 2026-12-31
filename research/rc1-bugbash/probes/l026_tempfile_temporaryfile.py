import tempfile
with tempfile.TemporaryFile() as f:
    f.write(b"xyz")
    f.seek(0)
    print(f.read())
