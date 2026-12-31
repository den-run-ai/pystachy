# tempfile's files are made from the descriptor of the exclusive open that creates them, with no
# second open by name, as CPython's opener gives _io.open() that descriptor (lib/_pystachy_tempfile.py,
# runtime.c's pys_open_fd and pys_bopen_fd; tools/fileprobe.c puts a link at the name between the
# two): a symbolic link put at a NamedTemporaryFile()'s name to another file changes nothing that
# the object writes, flushes and reads, in text and binary modes, and closing it removes the link;
# delete=False keeps the name, by which the file opens again; TemporaryFile() leaves no name in
# its directory; an "x" mode stays the file's mode, and a mode open() rejects names itself and
# leaves no file, as CPython checks the mode before it makes one; the descriptor is closed once,
# at close() and where no file object can be made of it
import os
import tempfile

d = tempfile.mkdtemp()
other = os.path.join(d, "other")
orig = os.path.join(d, "orig")
with open(other, "w") as f:
    f.write("other's text\n")


def swap(name: str) -> None:
    # (a symbolic link to other, put at name: ln -s makes it, os.replace() moves it there; the file
    # made at name stays reachable through the hard link orig)
    link = os.path.join(d, "link")
    os.system("ln '" + name + "' '" + orig + "' && ln -s '" + other + "' '" + link + "'")
    os.replace(link, name)


def show(binary: bool) -> None:
    # (what the file made at name and other hold)
    if binary:
        with open(orig, "rb") as fb:
            print(fb.read())
    else:
        with open(orig) as ft:
            print(repr(ft.read()))
    os.remove(orig)
    with open(other) as f:
        print(repr(f.read()))


t = tempfile.NamedTemporaryFile("w+", dir=d)
swap(t.name)
print(os.path.islink(t.name))
t.write("written\n")
t.flush()
print(t.mode)
show(False)
t.close()
print(os.path.islink(t.name), os.path.exists(other))

b = tempfile.NamedTemporaryFile(dir=d)
swap(b.name)
b.write(b"written\n")
b.flush()
print(b.mode)
show(True)
b.seek(0)
print(b.read())
b.close()
print(os.path.islink(b.name), os.path.exists(other))


def text_mode(x, mode: str) -> None:
    x.write("by " + mode + "\n")
    x.flush()
    print(x.mode, x.file.mode)
    with open(x.name) as f:
        print(repr(f.read()))
    x.close()


def binary_mode(y, mode: str) -> None:
    y.write(b"by " + mode.encode() + b"\n")
    y.flush()
    print(y.mode, y.file.mode)
    with open(y.name, "rb") as f:
        print(f.read())
    y.close()


text_mode(tempfile.NamedTemporaryFile("x", dir=d), "x")
text_mode(tempfile.NamedTemporaryFile("a+", dir=d), "a+")
binary_mode(tempfile.NamedTemporaryFile("xb", dir=d), "xb")
binary_mode(tempfile.NamedTemporaryFile("x+b", dir=d), "x+b")
binary_mode(tempfile.NamedTemporaryFile("ab", dir=d), "ab")

k = tempfile.NamedTemporaryFile("w", dir=d, delete=False)
k.write("kept\n")
k.close()
print(os.path.exists(k.name), os.path.dirname(k.name) == d)
with open(k.name) as f:
    print(repr(f.read()))
os.remove(k.name)

u = tempfile.TemporaryFile(dir=d)
print(sorted(os.listdir(d)))
u.write(b"no name")
u.seek(0)
print(u.read())
u.close()
v = tempfile.TemporaryFile("w+", dir=d)
print(sorted(os.listdir(d)), v.mode)
print(v.write("no name"))
v.close()

# (the descriptor is closed once: at close(), after which the next file opened takes its number and
# a second close() leaves that file alone, and where no file object can be made of it)
n = tempfile.NamedTemporaryFile(dir=d)
fd = n.fileno()
n.close()
g = open(other)
print(g.fileno() == fd)
n.close()
print(repr(g.read()))
g.close()
try:
    tempfile.NamedTemporaryFile("w", dir=d, buffering=0)
except ValueError as e:
    print("ValueError", e)
g = open(other)
print(g.fileno() == fd)
g.close()

try:
    tempfile.NamedTemporaryFile("xx", dir=d)
except ValueError as e:
    print("ValueError", e)
try:
    tempfile.NamedTemporaryFile("rw+b", dir=d)
except ValueError as e:
    print("ValueError", e)
try:
    tempfile.TemporaryFile("w+bt", dir=d)
except ValueError as e:
    print("ValueError", e)
try:
    tempfile.TemporaryFile("w", dir=d, buffering=0)
except ValueError as e:
    print("ValueError", e)
print(sorted(os.listdir(d)))
os.remove(other)
os.rmdir(d)
