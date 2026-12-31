import os, tempfile
fd, p = tempfile.mkstemp()
os.write(fd, b"12345")
os.close(fd)
st = os.stat(p)
print(st.st_size, isinstance(st, os.stat_result), st.st_mtime > 0)
os.remove(p)
