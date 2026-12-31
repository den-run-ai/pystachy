import os, stat, tempfile
fd, p = tempfile.mkstemp()
os.close(fd)
st = os.stat(p)
print(stat.S_ISREG(st.st_mode), stat.S_ISDIR(st.st_mode), st.st_size)
d = tempfile.mkdtemp()
print(stat.S_ISDIR(os.stat(d).st_mode))
os.remove(p)
os.rmdir(d)
