# tempfile's text files seek and tell (#2299): NamedTemporaryFile("w+") and TemporaryFile("w+").
import tempfile

with tempfile.NamedTemporaryFile("w+") as f:
    f.write("hello")
    f.seek(0)
    print(f.read(), f.tell())

with tempfile.TemporaryFile("w+") as t:
    t.write("abc\ndef\n")
    print(t.tell())
    t.seek(0)
    print(t.readlines(), t.tell())
