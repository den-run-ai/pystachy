# A regular file's size is a read-all allocation hint. Buffered prefixes (including a CR's
# lookahead), UTF-8, all newline modes, NUL bytes, and update-mode positions keep their meaning.
import os
import tempfile

d = tempfile.mkdtemp()
p = d + "/text"
texts = ["", "x", "a\rb\r\nc\n\0é日本\r", "x" * 65535 + "\r\n" + "é日本\r\0z\n" * 8193, "\r\n" * 65537]
for number, text in enumerate(texts):
    with open(p, "wb") as raw:
        raw.write(text.encode("utf-8"))
    for nl in [None, "", "\n", "\r", "\r\n"]:
        expected = text.replace("\r\n", "\n").replace("\r", "\n") if nl is None else text
        for take in [0, 1, 2, 4095]:
            with open(p, encoding="utf-8", newline=nl) as f:
                first = f.read(take)
                rest = f.read()
                after = f.read()
            print(number, repr(nl), take, first + rest == expected, len(rest), repr(after))
            # A returned string can be hashed, aliased and retained after more reads/allocations.
            kept = {rest: number}
            alias = rest
            print(kept[alias], alias == expected[len(first):])
        with open(p, encoding="utf-8", newline=nl) as f:
            line = f.readline()
            rest = f.read(-7)
            print("line", number, repr(nl), line + rest == expected, len(rest))

# Changes after open but before read are observed, including growth after an earlier EOF.
with open(p, "w", newline="") as w:
    w.write("old contents\r\n")
with open(p) as f:
    with open(p, "w", newline="") as w:
        w.write("new\r\n")
    print("replaced", repr(f.read()), repr(f.read()))
    with open(p, "a", newline="") as w:
        w.write("tail\r")
    print("appended", repr(f.read()), repr(f.read()))

# A read-all after a bounded prefix still leaves a following write at EOF, using raw bytes
# consumed rather than the translated string's length.
with open(p, "w", encoding="utf-8", newline="") as w:
    w.write("é\r\n" * 6000)
with open(p, "r+", encoding="utf-8") as f:
    print("update", repr(f.read(1)), len(f.read()), f.write("END"))
with open(p, encoding="utf-8", newline="") as f:
    print("written", f.read() == "é\r\n" * 6000 + "END")
os.remove(p)
os.rmdir(d)
