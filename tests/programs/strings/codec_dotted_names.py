# An encoding name is an alias, as written or with each "." read as "_", or else the codec's
# module name, which no "." may spell: "utf.8" and "latin.1" name no codec, where "iso.8859.1",
# "us.ascii" and "ansi_x3.4-1968" are aliases, and "utf_8", "latin_1" and "ascii" module names
def encode(s: str, encoding: str) -> None:
    try:
        print(repr(encoding), s.encode(encoding))
    except LookupError as e:
        print(repr(encoding), "LookupError:", e)


def decode(b: bytes, encoding: str) -> None:
    try:
        print(repr(encoding), repr(b.decode(encoding)))
    except LookupError as e:
        print(repr(encoding), "LookupError:", e)


names = ["utf.8", "UTF.8", "latin.1", "Latin.1", "utf_8", "UTF-8", "latin_1", "Latin 1", "ascii", "ASCII",
         "iso.8859.1", "iso8859.1", "us.ascii", "ansi_x3.4-1968", "iso_646.irv:1991", "u.8", "utf8.", ".ascii"]
for name in names:
    encode("ab", name)
    decode(b"ab", name)
encode("\xe9", "iso.8859.1")
decode(b"\xe9", "iso.8859.1")
