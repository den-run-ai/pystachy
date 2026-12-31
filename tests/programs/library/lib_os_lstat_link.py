# os.lstat() of a symbolic link (made with ln -s) is the link's, and os.stat() its target's, as is
# os.stat(..., follow_symlinks=False) the link's; a dangling link's lstat() succeeds where stat()
# raises CPython's FileNotFoundError, named by the link. (Following a link sets its access time,
# so the two results of the link are read with no follow between them.)
import os
import stat
import subprocess
import tempfile

d = tempfile.mkdtemp()
target = os.path.join(d, "target.txt")
link = os.path.join(d, "link")
with open(target, "w") as f:
    f.write("twelve bytes")
subprocess.run(["ln", "-s", target, link], check=True)
ls = os.lstat(link)
print(stat.S_ISLNK(ls.st_mode), stat.S_ISREG(ls.st_mode), ls.st_size == len(target))
print(stat.S_ISREG(os.stat(link).st_mode), os.stat(link).st_size, os.stat(link, follow_symlinks=False) == os.lstat(link))
os.remove(target)
print(stat.S_ISLNK(os.lstat(link).st_mode))
try:
    os.stat(link)
except FileNotFoundError as e:
    print(type(e).__name__, str(e).replace(d, "DIR"))
os.remove(link)
os.rmdir(d)
