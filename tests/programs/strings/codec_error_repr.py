# repr() of the UnicodeDecodeError and UnicodeEncodeError that bytes.decode() and str.encode()
# raise shows CPython's five arguments: the codec, the whole object, the range and the reason;
# the last one is not caught


def dec(b: bytes, encoding: str) -> None:
    try:
        b.decode(encoding)
    except UnicodeDecodeError as e:
        print(repr(e))
        print(str(e))


def enc(s: str, encoding: str, errors: str) -> None:
    try:
        s.encode(encoding, errors)
    except UnicodeEncodeError as e:
        print(repr(e))
        print(str(e))


dec(b"a\xffb", "ascii")
dec(b"a\xff\xfeb", "ascii")
dec(b"\xe2\x82", "utf-8")
dec(b"it's\xff", "utf-8")
dec(b"say \"hi\", it's\xff", "utf-8")
dec(b"\t\n\r\\\x00\x7f\x80", "utf-8")
dec(b"caf\xe9", "UTF8")
enc("x\ud800y", "utf-8", "strict")
enc("it's €€", "latin-1", "strict")
enc("é", "ascii", "strict")
enc("\U0001d11e", "latin-1", "strict")
enc("a\"b'cĀ", "latin-1", "strict")
enc("tab\there\n€", "us-ascii", "strict")
enc("x\ud800", "ascii", "surrogateescape")
enc("café €", "iso-8859-1", "surrogatepass")
try:
    bytearray(b"a\xffb").decode("ascii")
except ValueError as e:
    print(type(e).__name__, repr(e))
try:
    "€".encode("latin-1")
except UnicodeError as e:
    print(type(e).__name__, repr(e))
try:
    b"\xed\xa0\x80\xff".decode("utf-8", "surrogatepass")
except UnicodeDecodeError as e:
    print(repr(e))  # (CPython's exception, made for the surrogate the handler took, keeps its arguments)
    print(str(e))
b"ok \xc3\xa9".decode("utf-8").encode("ascii")  # (uncaught: the last line of its traceback)
