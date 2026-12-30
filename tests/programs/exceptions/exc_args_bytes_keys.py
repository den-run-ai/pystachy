# in a program that reads an exception's args and has tables of bytes keys (its own, and base64's):
# a str key's KeyError keeps the str as its args, and a bytes key's KeyError names the bytes, as
# CPython's do (compiled code raises it before the run time would, exceptions.gen_bytes_lookup)
import base64

raw = {b"k": 1}
seen = {b"x"}
names = {"a": 1}
pairs = {(b"p", 1): "one"}
print(base64.b64encode(b"hi"), raw[b"k"], b"x" in seen, pairs[(b"p", 1)])


def attempt(k: int) -> None:
    try:
        if k == 0:
            print(names["nope"])
        elif k == 1:
            print(raw[b"z"])
        elif k == 2:
            raw.pop(b"z")
        elif k == 3:
            del raw[b"z"]
        elif k == 4:
            raw[b"z"] += 1
        elif k == 5:
            seen.remove(b"q")
        elif k == 6:
            print(pairs[(b"p", 2)])
        else:
            names.pop("gone")
    except KeyError as e:
        print(k, str(e), repr(e))
        if k == 0 or k == 7:
            print(k, e.args)


for k in range(8):
    attempt(k)
raw[b"k"] += 5
seen.remove(b"x")
print(raw, seen, raw.pop(b"k"), raw)
