# A write to a Latin-1 file encodes its text after newline translation, as CPython's
# TextIOWrapper does: UnicodeEncodeError's position counts the "\r"s added, and repr() shows the
# translated text. A failed write leaves the file as it was; writelines() stops at the item that
# fails. The bytes written are the characters' own, read back in binary
import os
import tempfile

d = tempfile.mkdtemp()
p = os.path.join(d, "out.txt")


def attempt(f, text: str) -> None:
    try:
        print(f.write(text))
    except UnicodeEncodeError as e:
        print(repr(e))
        print(e)


with open(p, "w", encoding="latin-1", newline="\r\n") as f:
    attempt(f, "a\nb\n€\n")
    attempt(f, "café\nÿ\u0080 x\n")
    attempt(f, "ok€€zĀ\n")
    attempt(f, "\U0001d11e")
with open(p, "rb") as g:
    print(g.read())
with open(p, "w", encoding="iso-8859-1") as f:
    try:
        f.writelines(["oneé\n", "two☃\n", "three\n"])
    except UnicodeError as e:
        print(type(e).__name__, repr(e))
    attempt(f, "it's «» \"q\"\n")
with open(p, "rb") as g:
    print(g.read())
with open(p, "w", encoding="latin1") as f:
    attempt(f, "x" * 70 + "é" * 3 + "y" * 70 + " \n")
with open(p, encoding="latin-1") as f:
    t = f.read()
print(len(t), t.count("é"), t.endswith(" \n"))
os.remove(p)
os.rmdir(d)
