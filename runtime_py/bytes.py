"""Bytes and decoding: a part of the runtime written in the subset, which runtime.py names.

Sections:
    bytes
    a UTF-8 file's text: CPython's decoding, a chunk at a time

tools/split_runtime.py writes this docstring and the imports below it from its table of
sections; run it with --fix after adding a section or using a name of another part.
"""
import _rt

from runtime_py.text import (
    digit, lowc, mapcase, pys_str_contains, pys_str_count, pys_str_endswith, pys_str_find,
    pys_str_isascii, pys_str_join, pys_str_partition, pys_str_removeprefix, pys_str_removesuffix,
    pys_str_rfind, pys_str_rpartition, pys_str_rsplit, pys_str_split, pys_str_startswith, replaced,
    upc,
)
from runtime_py.descriptors import (
    buf_done, buf_open, put_text, pys_rt_repr_str, pys_str, repr_bytes,
)
from runtime_py.strs import pys_rt_raw, str_bytes


# ---------- bytes ----------
# A bytes object is a Str, its bytes a str's (see bytes in runtime.c), so its parameters here are
# strs. These are its operations: under names of their own where a str's does the same to the
# bytes (searches, replace of a non-empty old, a split at a separator), and apart where a bytes
# differs: its items are ints, its whitespace, case and digits are ASCII's, its widths count
# bytes, and replace() of an empty old puts new between bytes
def ascii_ws(c: int) -> bool:
    # a bytes's whitespace: space, \t, \n, \v, \f and \r
    return c == 32 or (c >= 9 and c <= 13)


def pys_bytes_has(b: str, x: int) -> int:
    # x in b, of an int x: a byte of b with that value
    if x < 0 or x > 255:
        raise ValueError("byte must be in range(0, 256)")
    for i in range(len(b)):
        if _rt.byte(b, i) == x:
            return 1
    return 0


def pys_bytes_contains(h: str, n: str) -> int:
    return pys_str_contains(h, n)


def pys_bytes_find(h: str, n: str, st: int, en: int) -> int:
    return pys_str_find(h, n, st, en)


def pys_bytes_rfind(h: str, n: str, st: int, en: int) -> int:
    return pys_str_rfind(h, n, st, en)


def pys_bytes_count(h: str, n: str, st: int, en: int) -> int:
    return pys_str_count(h, n, st, en)


def pys_bytes_index(h: str, n: str, st: int, en: int) -> int:
    i = pys_str_find(h, n, st, en)
    if i < 0:
        raise ValueError("subsection not found")
    return i


def pys_bytes_rindex(h: str, n: str, st: int, en: int) -> int:
    i = pys_str_rfind(h, n, st, en)
    if i < 0:
        raise ValueError("subsection not found")
    return i


def pys_bytes_startswith(h: str, n: str, st: int, en: int) -> int:
    return pys_str_startswith(h, n, st, en)


def pys_bytes_endswith(h: str, n: str, st: int, en: int) -> int:
    return pys_str_endswith(h, n, st, en)


def pys_bytes_replace(s: str, a: str, b: str) -> str:
    return replaced(s, a, b, -1)


def pys_bytes_replace_count(s: str, a: str, b: str, n: int) -> str:
    return replaced(s, a, b, n)


def pys_bytes_partition(s: str, sep: str) -> tuple[str, str, str]:
    return pys_str_partition(s, sep)


def pys_bytes_rpartition(s: str, sep: str) -> tuple[str, str, str]:
    return pys_str_rpartition(s, sep)


def pys_bytes_removeprefix(s: str, p: str) -> str:
    return pys_str_removeprefix(s, p)


def pys_bytes_removesuffix(s: str, p: str) -> str:
    return pys_str_removesuffix(s, p)


def pys_bytes_join(sep: str, l: list[str]) -> str:
    for i in range(len(l)):
        if _rt.null(l[i]):
            # (an item of a list[bytes | None]: CPython's TypeError names a bytes-like object)
            raise TypeError("sequence item " + str(i) + ": expected a bytes-like object, NoneType found")
    return pys_str_join(sep, l)


def ws_split(s: str, maxsplit: int, right: bool) -> list[str]:
    # s.split() or s.rsplit() of a bytes, at runs of ASCII whitespace; past maxsplit parts (when
    # it is not negative) the rest is one part, its whitespace at the far end kept
    out: list[str] = []
    n = len(s)
    left = maxsplit if maxsplit >= 0 else 9223372036854775807
    if not right:
        i = 0
        while True:
            while i < n and ascii_ws(_rt.byte(s, i)):
                i += 1
            if i >= n:
                return out
            if left == 0:
                out.append(s[i:])
                return out
            left -= 1
            j = i
            while j < n and not ascii_ws(_rt.byte(s, j)):
                j += 1
            out.append(s[i:j])
            i = j
    j = n
    while True:
        while j > 0 and ascii_ws(_rt.byte(s, j - 1)):
            j -= 1
        if j <= 0:
            break
        if left == 0:
            out.append(s[:j])
            break
        left -= 1
        i = j
        while i > 0 and not ascii_ws(_rt.byte(s, i - 1)):
            i -= 1
        out.append(s[i:j])
        j = i
    out.reverse()
    return out


def pys_bytes_split(s: str, sep: str, maxsplit: int) -> list[str]:
    if _rt.null(sep):
        return ws_split(s, maxsplit, False)
    return pys_str_split(s, sep, maxsplit)


def pys_bytes_rsplit(s: str, sep: str, maxsplit: int) -> list[str]:
    if _rt.null(sep):
        return ws_split(s, maxsplit, True)
    return pys_str_rsplit(s, sep, maxsplit)


def bstrip(s: str, cs: str, m: int) -> str:
    # m: 1 left, 2 right, 3 both; the bytes of cs (ASCII whitespace where cs is null)
    i = 0
    j = len(s)
    if m & 1:
        while i < j and (ascii_ws(_rt.byte(s, i)) if _rt.null(cs) else _rt.find_byte(cs, _rt.byte(s, i), 0, len(cs)) >= 0):
            i += 1
    if m & 2:
        while j > i and (ascii_ws(_rt.byte(s, j - 1)) if _rt.null(cs) else _rt.find_byte(cs, _rt.byte(s, j - 1), 0, len(cs)) >= 0):
            j -= 1
    return s[i:j]


def pys_bytes_strip(s: str, cs: str) -> str:
    return bstrip(s, cs, 3)


def pys_bytes_lstrip(s: str, cs: str) -> str:
    return bstrip(s, cs, 1)


def pys_bytes_rstrip(s: str, cs: str) -> str:
    return bstrip(s, cs, 2)


def pys_bytes_upper(s: str) -> str:
    return mapcase(s, 1)


def pys_bytes_lower(s: str) -> str:
    return mapcase(s, 0)


def pys_bytes_swapcase(s: str) -> str:
    return mapcase(s, 2)


def pys_bytes_capitalize(s: str) -> str:
    r = _rt.str_new(len(s))
    for i in range(len(s)):
        c = _rt.byte(s, i)
        if (i == 0 and lowc(c)) or (i > 0 and upc(c)):
            c ^= 32
        _rt.str_put(r, i, c)
    return _rt.str_done(r)


def bclass(s: str, k: int) -> int:
    # every byte of s (and there is one) an ASCII letter (k 1), letter or digit (2), digit (0),
    # or whitespace (3)
    if len(s) == 0:
        return 0
    for i in range(len(s)):
        c = _rt.byte(s, i)
        ok = ascii_ws(c) if k == 3 else digit(c) or (k > 0 and (lowc(c) or upc(c))) if k == 2 else digit(c) if k == 0 else lowc(c) or upc(c)
        if not ok:
            return 0
    return 1


def pys_bytes_isalpha(s: str) -> int:
    return bclass(s, 1)


def pys_bytes_isalnum(s: str) -> int:
    return bclass(s, 2)


def pys_bytes_isdigit(s: str) -> int:
    return bclass(s, 0)


def pys_bytes_isspace(s: str) -> int:
    return bclass(s, 3)


def bcased(s: str, up: bool) -> int:
    # b.isupper() (up) or b.islower(): a cased ASCII letter, and none of the other case
    cased = False
    for i in range(len(s)):
        c = _rt.byte(s, i)
        if (lowc(c) and up) or (upc(c) and not up):
            return 0
        cased = cased or lowc(c) or upc(c)
    return 1 if cased else 0


def pys_bytes_isupper(s: str) -> int:
    return bcased(s, True)


def pys_bytes_islower(s: str) -> int:
    return bcased(s, False)


def pys_bytes_isascii(s: str) -> int:
    return pys_str_isascii(s)


def bpad(s: str, w: int, fill: str, how: int, name: str) -> str:
    # how: 0 right, 1 left, 2 center; widths count bytes; fill is null for a space, else one byte
    if not _rt.null(fill) and len(fill) != 1:
        raise TypeError(name + "() argument 2 must be a byte string of length 1, not bytes")
    c = 32 if _rt.null(fill) else _rt.byte(fill, 0)
    if len(s) >= w:
        return s
    gap = w - len(s)
    left = 0 if how == 1 else gap if how == 0 else gap // 2 + (gap & w & 1)  # CPython's centering
    r = _rt.str_new(w)
    for i in range(left):
        _rt.str_put(r, i, c)
    _rt.copy(r, left, s, 0, len(s))
    for i in range(left + len(s), w):
        _rt.str_put(r, i, c)
    return _rt.str_done(r)


def pys_bytes_ljust(s: str, w: int, fill: str) -> str:
    return bpad(s, w, fill, 1, "ljust")


def pys_bytes_rjust(s: str, w: int, fill: str) -> str:
    return bpad(s, w, fill, 0, "rjust")


def pys_bytes_center(s: str, w: int, fill: str) -> str:
    return bpad(s, w, fill, 2, "center")


def pys_bytes_zfill(s: str, w: int) -> str:
    if len(s) >= w:
        return s
    z = w - len(s)
    r = _rt.str_new(w)
    for i in range(z):
        _rt.str_put(r, i, 48)
    _rt.copy(r, z, s, 0, len(s))
    if len(s) > 0 and (_rt.byte(s, 0) == 43 or _rt.byte(s, 0) == 45):
        # a sign moves in front of the zeros
        _rt.str_put(r, 0, _rt.byte(s, 0))
        _rt.str_put(r, z, 48)
    return _rt.str_done(r)


def pys_bytes_splitlines(s: str, keep: int) -> list[str]:
    # the lines of a bytes end at \n, \r or \r\n only
    out: list[str] = []
    i = 0
    n = len(s)
    while i < n:
        j = i
        while j < n and _rt.byte(s, j) != 10 and _rt.byte(s, j) != 13:
            j += 1
        e = j
        if j < n:
            e = j + 2 if _rt.byte(s, j) == 13 and j + 1 < n and _rt.byte(s, j + 1) == 10 else j + 1
        out.append(s[i:e] if keep else s[i:j])
        i = e
    return out


def pys_bytes_hex(s: str) -> str:
    r = _rt.str_new(2 * len(s))
    for i in range(len(s)):
        c = _rt.byte(s, i)
        _rt.str_put(r, 2 * i, (48 if c >> 4 < 10 else 87) + (c >> 4))
        _rt.str_put(r, 2 * i + 1, (48 if c & 15 < 10 else 87) + (c & 15))
    return _rt.str_done(r)


def pys_bytes_hex_sep(s: str, sep: str, chars: int, per: int) -> str:
    # s.hex(sep, per) as CPython's (Python/pystrhex.c): sep (null: none), one ASCII character of a
    # str (chars 1) or byte of a bytes, between the groups of per bytes, which count from the
    # right where per is positive, from the left where it is negative (no groups where it is 0)
    if per > 2147483647 or per < -2147483648:
        raise OverflowError("Python int too large to convert to C int")  # (a C int argument)
    if _rt.null(sep):
        return pys_bytes_hex(s)
    k = len(sep)
    if chars == 1:
        k = 0
        i = 0
        while i < len(sep):
            i += u8seq(sep, i, len(sep))
            k += 1
    if k != 1:
        raise ValueError("sep must be length 1.")
    c = _rt.byte(sep, 0)
    if c > 127:
        raise ValueError("sep must be ASCII.")
    n = len(s)
    g = per if per >= 0 else -per
    r = _rt.str_new(2 * n + ((n - 1) // g if g > 0 and n > 0 else 0))
    j = 0
    for i in range(n):
        if g > 0 and i > 0 and ((per > 0 and (n - i) % g == 0) or (per < 0 and i % g == 0)):
            _rt.str_put(r, j, c)
            j += 1
        b = _rt.byte(s, i)
        _rt.str_put(r, j, (48 if b >> 4 < 10 else 87) + (b >> 4))
        _rt.str_put(r, j + 1, (48 if b & 15 < 10 else 87) + (b & 15))
        j += 2
    return _rt.str_done(r)


def pys_bytes_maketrans(frm: str, to: str) -> str:
    # bytes.maketrans(frm, to): the 256 bytes that map each byte of frm to the byte of to in its
    # place (the last, for a byte frm holds twice), and every other byte to itself
    if len(frm) != len(to):
        raise ValueError("maketrans arguments must have same length")
    r = _rt.str_new(256)
    for i in range(256):
        _rt.str_put(r, i, i)
    for i in range(len(frm)):
        _rt.str_put(r, _rt.byte(frm, i), _rt.byte(to, i))
    return _rt.str_done(r)


def pys_bytes_translate(s: str, table: str, delete: str) -> str:
    # s.translate(table, delete): the bytes of s that delete (null: b"") does not hold, each
    # mapped by table, 256 bytes (null: None, which maps none)
    if not _rt.null(table) and len(table) != 256:
        raise ValueError("translation table must be 256 characters long")
    n = len(s)
    keep = n
    if not _rt.null(delete) and len(delete) > 0:
        keep = 0
        for i in range(n):
            if _rt.find_byte(delete, _rt.byte(s, i), 0, len(delete)) < 0:
                keep += 1
    r = _rt.str_new(keep)
    j = 0
    for i in range(n):
        c = _rt.byte(s, i)
        if keep < n and _rt.find_byte(delete, c, 0, len(delete)) >= 0:
            continue
        _rt.str_put(r, j, c if _rt.null(table) else _rt.byte(table, c))
        j += 1
    return _rt.str_done(r)


def hexval(c: int) -> int:
    return c - 48 if digit(c) else c - 87 if c >= 97 and c <= 102 else c - 55 if c >= 65 and c <= 70 else -1


def pys_bytes_fromhex(s: str) -> str:
    # bytes.fromhex(s): pairs of hexadecimal digits, ASCII whitespace between them
    out: list[int] = []
    i = 0
    n = len(s)
    while True:
        while i < n and ascii_ws(_rt.byte(s, i)):
            i += 1
        if i >= n:
            break
        hi = hexval(_rt.byte(s, i))
        lo = hexval(_rt.byte(s, i + 1)) if i + 1 < n else -1
        if hi < 0 or lo < 0:
            raise ValueError("non-hexadecimal number found in fromhex() arg at position " + str(i if hi < 0 else i + 1))
        out.append(hi * 16 + lo)
        i += 2
    return pys_bytes_from_list(out)


def pys_bytes_from_list(xs: list[int]) -> str:
    # bytes(xs) of a list of ints. Each item's low byte is stored and the items' bits are
    # gathered, so the range is tested once, after a loop that has no exit: an int below 0 or
    # above 255 leaves a bit outside the low eight. The error is CPython's whichever item is
    # the first out of range, and nothing sees the bytes of a list that has one
    n = len(xs)
    r = _rt.str_new(n)
    bits = 0
    for i in range(n):
        x = xs[i]
        bits |= x
        _rt.str_put(r, i, x & 255)
    if bits < 0 or bits > 255:
        raise ValueError("bytes must be in range(0, 256)")
    return _rt.str_done(r)


def pys_bytes_zeros(n: int) -> str:
    # bytes(n): n zero bytes
    if n < 0:
        raise ValueError("negative count")
    return _rt.str_done(_rt.str_new(n))


# ---- codecs: str.encode() and bytes.decode() with CPython's UTF-8, Latin-1 and ASCII codecs
# and error handlers. A str holds UTF-8, where a surrogate is its three bytes (ED A0 80 to ED BF
# BF, which decode with "surrogateescape" or "surrogatepass" makes)
def codec_of(encoding: str) -> int:
    # the codec an encoding names, as codecs.lookup() finds it among encodings.aliases: 0 UTF-8,
    # 1 Latin-1, 2 ASCII, else CPython's LookupError. The name is normalized as
    # encodings.normalize_encoding does: lower case, other characters than letters, digits and
    # '.' one '_' between the parts
    norm = ""
    punct = False
    for i in range(len(encoding)):
        c = _rt.byte(encoding, i)
        if digit(c) or lowc(c) or upc(c) or c == 46:
            if punct and len(norm) > 0:
                norm += "_"
            norm += chr(c | 32 if upc(c) else c)
            punct = False
        else:
            punct = True
    alias = norm.replace(".", "_")
    for nm in [norm, alias]:
        if nm in ["utf_8", "cp65001", "u8", "utf", "utf8", "utf8_ucs2", "utf8_ucs4"]:
            return 0
        if nm in ["latin_1", "8859", "cp819", "csisolatin1", "ibm819", "iso8859", "iso8859_1", "iso_8859_1",
                  "iso_8859_1_1987", "iso_ir_100", "l1", "latin", "latin1"]:
            return 1
        if nm in ["ascii", "646", "ansi_x3.4_1968", "ansi_x3.4_1986", "ansi_x3_4_1968", "cp367", "csascii",
                  "ibm367", "iso646_us", "iso_646.irv_1991", "iso_ir_6", "us", "us_ascii"]:
            return 2
    raise LookupError("unknown encoding: " + encoding)


def codec_name(k: int) -> str:
    return "utf-8" if k == 0 else "latin-1" if k == 1 else "ascii"


def u8seq(s: str, i: int, n: int) -> int:
    # the length of the UTF-8 character at s[i] (a surrogate's three bytes are one), as a str
    # holds it and runtime.c's u8char counts it; 1 for a byte that begins none, which an
    # overlong sequence's first byte and one past U+10FFFF's do (#1587)
    c = _rt.byte(s, i)
    if c < 0xC2 or c > 0xF4:
        return 1
    k = 2 if c < 0xE0 else 3 if c < 0xF0 else 4
    if i + k > n:
        return 1
    for j in range(i + 1, i + k):
        if _rt.byte(s, j) & 0xC0 != 0x80:
            return 1
    c2 = _rt.byte(s, i + 1)
    if (c == 0xE0 and c2 < 0xA0) or (c == 0xF0 and c2 < 0x90) or (c == 0xF4 and c2 >= 0x90):
        return 1
    return k


def u8cp(s: str, i: int, k: int) -> int:
    # the code point of the k bytes of UTF-8 at s[i] (k 1: the byte)
    if k == 1:
        return _rt.byte(s, i)
    v = _rt.byte(s, i) & (0x1F if k == 2 else 0x0F if k == 3 else 0x07)
    for j in range(i + 1, i + k):
        v = (v << 6) | (_rt.byte(s, j) & 0x3F)
    return v


def u8put(out: list[str], cp: int) -> None:
    # the UTF-8 bytes of code point cp (a surrogate's too), each as chr() writes a byte
    if cp < 0x80:
        out.append(chr(cp))
    elif cp < 0x800:
        out.append(chr(0xC0 | (cp >> 6)) + chr(0x80 | (cp & 0x3F)))
    elif cp < 0x10000:
        out.append(chr(0xE0 | (cp >> 12)) + chr(0x80 | ((cp >> 6) & 0x3F)) + chr(0x80 | (cp & 0x3F)))
    else:
        out.append(chr(0xF0 | (cp >> 18)) + chr(0x80 | ((cp >> 12) & 0x3F)) + chr(0x80 | ((cp >> 6) & 0x3F)) + chr(0x80 | (cp & 0x3F)))


def hexpart(v: int, n: int) -> str:
    # v as n lower-case hexadecimal digits
    r = _rt.str_new(n)
    for i in range(n):
        d = (v >> (4 * (n - 1 - i))) & 15
        _rt.str_put(r, i, (48 if d < 10 else 87) + d)
    return _rt.str_done(r)


def escaped(cp: int) -> str:
    # \xNN, \uNNNN or \UNNNNNNNN, as CPython's UnicodeEncodeError message and "backslashreplace"
    # write a code point
    return "\\x" + hexpart(cp, 2) if cp < 0x100 else "\\u" + hexpart(cp, 4) if cp < 0x10000 else "\\U" + hexpart(cp, 8)


def pys_str_encode(s: str, encoding: str, errors: str) -> str:
    # s.encode(encoding, errors): the bytes; the characters the codec cannot encode (a surrogate
    # in UTF-8, above U+00FF or U+007F) go to the error handler in runs, as CPython gives them.
    # An omitted (null) encoding is UTF-8, omitted errors "strict"
    k = 0 if _rt.null(encoding) else codec_of(encoding)
    if _rt.null(errors):
        errors = "strict"
    if k == 1:
        return latin1_encode(s, errors)
    return encode_text(s, k, errors)


def pys_rt_latin1_encode(s: str) -> str:
    # runtime.c's: the bytes of a write's text to a Latin-1 file, as CPython's strict codec
    # makes them
    return latin1_encode(s, "strict")


@_rt.unchecked
def text_raw(n: int) -> str:
    # a new str of n bytes for its maker to write, its NUL after them written: no cached hash or
    # count of characters
    s = pys_rt_raw(_rt.sizeof("Str") + n + 1)
    _rt.set(s, "Str.len", n)
    _rt.set(s, "Str.dict_hash", 0)
    _rt.set(s, "Str.chars1", 0)
    _rt.put_byte(str_bytes(_rt.as_str(s)), n, 0)
    return _rt.as_str(s)


@_rt.unchecked
def latin1_encode(s: str, errors: str) -> str:
    # s.encode("latin-1", errors): where every character is below U+0100, its byte, a byte that
    # begins no UTF-8 character as it is (one chr() wrote, as u8seq reads it); else encode_text's,
    # which gives the characters past U+00FF to the error handler
    if pys_str_isascii(s) == 1:
        return s
    n = len(s)
    p = str_bytes(s)
    m = n  # the result's length: a byte for each character
    i = 0
    while i < n:
        c = _rt.byte_at(p, i)
        if c < 0xC2 or c > 0xF4:
            i += 1  # (ASCII, or a byte that begins no character)
        elif c < 0xC4 and i + 1 < n and _rt.byte_at(p, i + 1) & 0xC0 == 0x80:
            m -= 1  # (U+0080 to U+00FF: two bytes, one character)
            i += 2
        elif u8seq(s, i, n) == 1:
            i += 1
        else:
            return encode_text(s, 1, errors)
    r = text_raw(m)
    q = str_bytes(r)
    i = 0
    j = 0
    while i < n:
        c = _rt.byte_at(p, i)
        if c >= 0xC2 and c < 0xC4 and i + 1 < n and _rt.byte_at(p, i + 1) & 0xC0 == 0x80:
            _rt.put_byte(q, j, ((c & 0x1F) << 6) | (_rt.byte_at(p, i + 1) & 0x3F))
            i += 2
        else:
            _rt.put_byte(q, j, c)
            i += 1
        j += 1
    return r


def encode_text(s: str, k: int, errors: str) -> str:
    # s.encode() by codec k (0 UTF-8, 1 Latin-1, 2 ASCII) and error handler errors
    if pys_str_isascii(s) == 1 or (k == 0 and _rt.find_byte(s, 0xED, 0, len(s)) < 0):
        return s  # (only ED begins a surrogate's bytes)
    limit = 0x80 if k == 2 else 0x100 if k == 1 else 0x110000
    out: list[str] = []
    n = len(s)
    i = 0
    start = 0
    pos = 0  # out holds the bytes of s[:start]; s[:i] holds pos characters
    while i < n:
        m = u8seq(s, i, n)
        cp = u8cp(s, i, m)
        surr = cp >= 0xD800 and cp <= 0xDFFF and m == 3
        if cp < 0x80 or (k == 0 and not surr):
            i += m
            pos += 1
            continue
        out.append(s[start:i])
        if cp < limit and not surr:
            out.append(chr(cp))  # (Latin-1: the byte)
            i += m
            pos += 1
            start = i
            continue
        first = pos
        cps: list[int] = []
        while i < n:
            m = u8seq(s, i, n)
            cp = u8cp(s, i, m)
            surr = cp >= 0xD800 and cp <= 0xDFFF and m == 3
            if cp < limit and not surr:
                break
            cps.append(cp)
            i += m
            pos += 1
        out.append(encode_error(s, cps, first, k, errors))
        start = i
    out.append(s[start:])
    return "".join(out)


def pys_unicode_error_str(dec: int, encoding: str, obj: str, start: int, end: int, reason: str) -> str:
    # str() of UnicodeDecodeError(encoding, obj, start, end, reason) (dec 1: obj a bytes) or of
    # UnicodeEncodeError(...) (obj a str, whose characters start and end count), as CPython's
    # (Objects/exceptions.c): the one byte or character at start, or the range to end
    n = len(obj)
    if dec == 1:
        if start >= 0 and start < n and end >= 0 and end <= n and end == start + 1:
            return "'" + encoding + "' codec can't decode byte 0x" + hexpart(_rt.byte(obj, start), 2) + " in position " + str(start) + ": " + reason
        return "'" + encoding + "' codec can't decode bytes in position " + str(start) + "-" + str(end - 1) + ": " + reason
    i = 0
    chars = 0
    bad = 0
    while i < n:
        m = u8seq(obj, i, n)
        if chars == start:
            bad = u8cp(obj, i, m)
        i += m
        chars += 1
    if start >= 0 and start < chars and end >= 0 and end <= chars and end == start + 1:
        return "'" + encoding + "' codec can't encode character '" + escaped(bad) + "' in position " + str(start) + ": " + reason
    return "'" + encoding + "' codec can't encode characters in position " + str(start) + "-" + str(end - 1) + ": " + reason


def pys_rt_raise_args(kind: str, msg: str, args: str, enc: str, obj: str, start: int, end: int, reason: str) -> None: ...


@_rt.unchecked
def unicode_raise(dec: int, encoding: str, obj: str, start: int, end: int, reason: str, msg: str) -> None:
    # raise UnicodeDecodeError(encoding, obj, start, end, reason) (dec 1: obj a bytes) or
    # UnicodeEncodeError(...), whose str() is msg, with the arguments repr(e) shows, and those
    # arguments themselves, which an encode error keeps as its args (runtime.c's pys_rt_raise_args)
    b = _rt.local("Buf")
    buf_open(b)
    pys_rt_repr_str(b, encoding)
    put_text(b, ", ")
    if dec == 1:
        repr_bytes(b, obj)
    else:
        pys_rt_repr_str(b, obj)
    put_text(b, ", " + str(start) + ", " + str(end) + ", ")
    pys_rt_repr_str(b, reason)
    pys_rt_raise_args("UnicodeDecodeError" if dec == 1 else "UnicodeEncodeError", msg, buf_done(b), encoding, obj, start, end, reason)


def encode_error(s: str, cps: list[int], pos: int, k: int, errors: str) -> str:
    # the bytes error handler errors makes of code points cps, from character pos of str s on,
    # which codec k cannot encode, as CPython's handlers make them
    if errors == "replace":
        return "?" * len(cps)
    if errors == "ignore":
        return ""
    out: list[str] = []
    if errors == "backslashreplace":
        for cp in cps:
            out.append(escaped(cp))
        return "".join(out)
    if errors == "xmlcharrefreplace":
        for cp in cps:
            out.append("&#" + str(cp) + ";")
        return "".join(out)
    j = 0
    if errors == "surrogateescape":
        while j < len(cps) and cps[j] >= 0xDC80 and cps[j] <= 0xDCFF:
            j += 1
        if j == len(cps):
            for cp in cps:
                out.append(chr(cp - 0xDC00))
            return "".join(out)
    elif errors == "surrogatepass" and k == 0:
        for cp in cps:
            u8put(out, cp)
        return "".join(out)
    elif errors != "strict" and errors != "surrogatepass":
        raise LookupError("unknown error handler name '" + errors + "'")
    start = pos + j
    end = pos + len(cps)
    reason = "surrogates not allowed" if k == 0 else "ordinal not in range(256)" if k == 1 else "ordinal not in range(128)"
    if end - start == 1:
        msg = "'" + codec_name(k) + "' codec can't encode character '" + escaped(cps[j]) + "' in position " + str(start) + ": " + reason
    else:
        msg = "'" + codec_name(k) + "' codec can't encode characters in position " + str(start) + "-" + str(end - 1) + ": " + reason
    unicode_raise(0, codec_name(k), s, start, end, reason, msg)
    return ""


@_rt.unchecked
def u8char(p: _rt.Ptr, i: int, n: int) -> int:
    # the length of the UTF-8 character at byte i of the n at p, as CPython's decoder reads it
    # (stringlib's utf8_decode), or 0 where the bytes from i on are none (u8bad tells why, and
    # how many)
    c = _rt.byte_at(p, i)
    if c < 0xC2 or c > 0xF4:
        return 0
    k = 2 if c < 0xE0 else 3 if c < 0xF0 else 4
    lo = 0xA0 if c == 0xE0 else 0x90 if c == 0xF0 else 0x80
    hi = 0x9F if c == 0xED else 0x8F if c == 0xF4 else 0xBF
    for j in range(i + 1, i + k):
        if j >= n:
            return 0
        d = _rt.byte_at(p, j)
        if d < lo or d > hi:
            return 0
        lo = 0x80
        hi = 0xBF
    return k


@_rt.unchecked
def u8bad(p: _rt.Ptr, i: int, n: int) -> int:
    # where the bytes from byte i of the n at p on that are no character end (u8char 0), as
    # CPython's decoder gives them to the error handler; minus that end where the data ends first
    c = _rt.byte_at(p, i)
    if c < 0xC2 or c > 0xF4:
        return i + 1  # (invalid start byte)
    k = 2 if c < 0xE0 else 3 if c < 0xF0 else 4
    lo = 0xA0 if c == 0xE0 else 0x90 if c == 0xF0 else 0x80
    hi = 0x9F if c == 0xED else 0x8F if c == 0xF4 else 0xBF
    for j in range(i + 1, i + k):
        if j >= n:
            return -n  # (unexpected end of data)
        d = _rt.byte_at(p, j)
        if d < lo or d > hi:
            return j  # (invalid continuation byte)
        lo = 0x80
        hi = 0xBF
    return i + k


def pys_bytes_decode(b: str, encoding: str, errors: str) -> str:
    # b.decode(encoding, errors): the str; the bytes the codec cannot decode go to the error
    # handler as CPython's decoder gives them (an omitted encoding is UTF-8, as in encode). An
    # empty b is the empty str whatever its encoding names: CPython looks no codec up for it
    if len(b) == 0:
        return b
    k = 0 if _rt.null(encoding) else codec_of(encoding)
    if _rt.null(errors):
        errors = "strict"
    if k == 1:
        return pys_rt_latin1_decode(b)
    if pys_str_isascii(b) == 1:
        return b
    out: list[str] = []
    n = len(b)
    i = 0
    start = 0  # out holds the characters of b[:start]
    first = -1  # where the first error surrogatepass took began (fend, fwhy: its end and reason)
    fend = 0
    fwhy = ""
    while i < n:
        c = _rt.byte(b, i)
        if c < 0x80:
            i += 1
            continue
        m = u8char(str_bytes(b), i, n) if k == 0 else 0
        if m > 0:
            i += m  # (its bytes are the str's)
            continue
        end = u8bad(str_bytes(b), i, n) if k == 0 else i + 1
        why = "ordinal not in range(128)" if k == 2 else "invalid start byte" if end == i + 1 and (c < 0xC2 or c > 0xF4) else "unexpected end of data" if end < 0 else "invalid continuation byte"
        end = -end if end < 0 else end
        out.append(b[start:i])
        rep = decode_error(b, i, end, k, errors, why, first, fend, fwhy)
        if first < 0 and errors == "surrogatepass":
            first = i
            fend = end
            fwhy = why
        out.append(rep[0])
        i = rep[1]
        start = i
    out.append(b[start:])
    return "".join(out)


def pys_rt_latin1_decode(b: str) -> str:
    # b.decode("latin-1"), which never fails
    if pys_str_isascii(b) == 1:
        return b
    return pys_rt_latin1_decode_at(str_bytes(b), len(b))


@_rt.unchecked
def high_bytes(p: _rt.Ptr, n: int) -> int:
    # how many of the n bytes at p are 0x80 or more: one at a time to an eight-byte boundary,
    # then a word at a time, whose bytes' high bits gather in the bytes of a sum (of at most 255
    # words, so that none carries) that two folds add up, then the bytes left
    h = 0
    i = 0
    while i < n and (_rt.addr(p) + i) & 7 != 0:
        h += _rt.byte_at(p, i) >> 7
        i += 1
    while n - i >= 8:
        w = _rt.offset(p, i)
        m = (n - i) >> 3
        if m > 255:
            m = 255
        acc = 0
        for k in range(m):
            acc = _rt.wrap_add(acc, _rt.lshr(_rt.word(w, k), 7) & 0x0101010101010101)  # (bit 63 a lane's)
        acc = (acc & 0x00FF00FF00FF00FF) + (_rt.lshr(acc, 8) & 0x00FF00FF00FF00FF)
        h += _rt.lshr(_rt.wrap_mul(acc, 0x0001000100010001), 48)
        i += m * 8
    while i < n:
        h += _rt.byte_at(p, i) >> 7
        i += 1
    return h


@_rt.unchecked
def pys_rt_latin1_decode_at(p: _rt.Ptr, n: int) -> str:
    # the str of the n bytes at p as Latin-1 decodes them (runtime.c's reads from a Latin-1 file,
    # from their buffer): each is a character, whose two bytes of UTF-8 one from 0x80 on becomes
    h = high_bytes(p, n)
    if h == 0:
        return pys_str(p, n)
    r = text_raw(n + h)
    q = str_bytes(r)
    j = 0
    for i in range(n):
        c = _rt.byte_at(p, i)
        if c < 0x80:
            _rt.put_byte(q, j, c)
            j += 1
        else:
            _rt.put_byte(q, j, 0xC0 | (c >> 6))
            _rt.put_byte(q, j + 1, 0x80 | (c & 0x3F))
            j += 2
    return r


def decode_error(b: str, start: int, end: int, k: int, errors: str, why: str, first: int, fend: int, fwhy: str) -> tuple[str, int]:
    # what error handler errors makes of the bytes b[start:end], which codec k cannot decode (for
    # why), and where decoding goes on, as CPython's handlers do. Where surrogatepass took an
    # earlier error, from first to fend for fwhy, CPython made its exception then, and raises it
    # now with those arguments, though its message tells of this one
    out: list[str] = []
    if errors == "replace":
        u8put(out, 0xFFFD)
        return ("".join(out), end)
    if errors == "ignore":
        return ("", end)
    if errors == "backslashreplace":
        for j in range(start, end):
            out.append("\\x" + hexpart(_rt.byte(b, j), 2))
        return ("".join(out), end)
    if errors == "surrogateescape":
        for j in range(start, end):
            u8put(out, 0xDC00 + _rt.byte(b, j))
        return ("".join(out), end)
    if errors == "surrogatepass" and k == 0 and len(b) - start >= 3:
        b1 = _rt.byte(b, start)
        b2 = _rt.byte(b, start + 1)
        b3 = _rt.byte(b, start + 2)
        cp = ((b1 & 0x0F) << 12) | ((b2 & 0x3F) << 6) | (b3 & 0x3F)
        if b1 & 0xF0 == 0xE0 and b2 & 0xC0 == 0x80 and b3 & 0xC0 == 0x80 and cp >= 0xD800 and cp <= 0xDFFF:
            return (b[start : start + 3], start + 3)  # (a surrogate's three bytes, as a str holds it)
    if errors == "xmlcharrefreplace" or errors == "namereplace":
        raise TypeError("don't know how to handle UnicodeDecodeError in error callback")
    if errors != "strict" and errors != "surrogatepass":
        raise LookupError("unknown error handler name '" + errors + "'")
    if end - start == 1:
        msg = "'" + codec_name(k) + "' codec can't decode byte 0x" + hexpart(_rt.byte(b, start), 2) + " in position " + str(start) + ": " + why
    else:
        msg = "'" + codec_name(k) + "' codec can't decode bytes in position " + str(start) + "-" + str(end - 1) + ": " + why
    if first >= 0:
        unicode_raise(1, codec_name(k), b, first, fend, fwhy, msg)
    unicode_raise(1, codec_name(k), b, start, end, why, msg)
    return ("", end)


# ---------- a UTF-8 file's text: CPython's decoding, a chunk at a time ----------
# runtime.c reads a UTF-8 text file's bytes through C stdio, and its feed gives this code the
# chunk CPython's TextIOWrapper would decode next, before the reads take its bytes: 8,192 bytes,
# or more for a read(n) (textiowrapper_read_chunk), after the bytes of a character the last
# chunk ended without completing. CPython's decoder is the codec's incremental one, within
# IncrementalNewlineDecoder for newline None or "" (lib/io.py's TextIOWrapper._decode ports
# both), so its UnicodeDecodeError comes as a read reaches a chunk, its object is that chunk
# with the bytes it continues, and its position counts the bytes before newline translation.


@_rt.unchecked
def pys_rt_utf8_rows() -> _rt.Ptr:
    # the table of the rows of the bytes, made at its first use (a row is never 0)
    rows = _rt.static("utf8_rows", 256)
    if _rt.word(rows, 255) == 0:
        for b in range(256):
            _rt.put(rows, b, pys_rt_utf8_row(b))
    return rows


def pys_rt_utf8_row(b: int) -> int:
    # the row of byte b in the table of them (pys_rt_utf8_rows): for each state of
    # a UTF-8 decoder, a shift s, the state b leads to, at bits s to s + 5. The states: 0 between
    # characters; 6 an error, which stays; 12, 18 and 36 with one, two and three continuation bytes
    # to come; 24 and 30 after E0 and ED, and 42 and 48 after F0 and F4, whose next byte is narrower
    # (no overlong form, surrogate or code point past U+10FFFF), as CPython's decoder reads them
    first = 6
    if b < 0x80:
        first = 0
    elif b >= 0xC2 and b < 0xE0:
        first = 12
    elif b == 0xE0:
        first = 24
    elif b == 0xED:
        first = 30
    elif b >= 0xE1 and b < 0xF0:
        first = 18
    elif b == 0xF0:
        first = 42
    elif b >= 0xF1 and b < 0xF4:
        first = 36
    elif b == 0xF4:
        first = 48
    cont = b >= 0x80 and b < 0xC0
    r = first | 6 << 6
    r |= (0 if cont else 6) << 12
    r |= (12 if cont else 6) << 18
    r |= (12 if b >= 0xA0 and b < 0xC0 else 6) << 24
    r |= (12 if b >= 0x80 and b < 0xA0 else 6) << 30
    r |= (18 if cont else 6) << 36
    r |= (18 if b >= 0x90 and b < 0xC0 else 6) << 42
    r |= (18 if b >= 0x80 and b < 0x90 else 6) << 48
    return r


@_rt.unchecked
def pys_rt_utf8_chunk(p: _rt.Ptr, n: int, final: int, nl: int) -> int:
    # the n bytes at p, which a chunk's decoding is given (final: the file's end, where none
    # may wait): -1 - i where those from i on hold the first bytes that are no character
    # (pys_rt_utf8_fail raises its error); else chars << 3 | cr << 2 | tail, with len() of the
    # text the decoding gives, whether a \r it ends with waits for the next chunk, and the
    # bytes at the end, a character they begin, that wait with it. nl: bit 0, a \r waits from
    # the last chunk; bit 1, newline None or "" (the newline decoder); bit 2, newline None,
    # whose \r\n is one \n. A word at a time: eight ASCII bytes between characters (none a \r,
    # where newline None reads \r\n as one) go by at once; another word's go through the rows of
    # pys_rt_utf8_row, a byte each, with no branch on them, which mixed text mispredicts. Only after
    # an error does the code go back, to find where it begins, from where a word began between
    # characters (good)
    ones = 72340172838076673  # (0x0101010101010101)
    highs = -9187201950435737472  # (0x8080808080808080: a byte past ASCII)
    crs = 940422246894996749  # (0x0D0D0D0D0D0D0D0D)
    tr = nl & 4
    rows = pys_rt_utf8_rows()
    w = _rt.words(1)
    i = 0
    chars = 0  # (the bytes that begin a character: no continuation byte, 10xxxxxx)
    pairs = 0  # (\r\n, for newline None, each counted at its \r)
    s = 0  # (the rows' state, a shift, in its low six bits: 0 between characters, 6 an error)
    good = 0
    while n - i >= 8:
        _rt.cpy(w, _rt.offset(p, i), 8)
        v = _rt.word(w, 0)
        c = 0
        if tr != 0:
            x = v ^ crs
            c = _rt.wrap_sub(x, ones) & (x ^ -1) & highs  # (not 0 where a byte is \r)
        if s & 63 == 0:
            if (v | c) & highs == 0:
                i += 8
                chars += 8
                continue
            good = i
        for k in range(8):
            s = _rt.lshr(_rt.word(rows, _rt.byte_at(p, i + k)), s & 63)
        if s & 63 == 6:
            break
        chars += 8 - _rt.lshr(_rt.wrap_mul(_rt.lshr(v & _rt.shl(v ^ -1, 1) & highs, 7), ones), 56)
        if c != 0:
            for k in range(8):
                if _rt.byte_at(p, i + k) == 13 and i + k + 1 < n and _rt.byte_at(p, i + k + 1) == 10:
                    pairs += 1
        i += 8
    if s & 63 == 0:
        good = i
    while i < n and s & 63 != 6:  # (the last bytes)
        c = _rt.byte_at(p, i)
        s = _rt.lshr(_rt.word(rows, c), s & 63)
        if c & 0xC0 != 0x80:
            chars += 1
        if c == 13 and tr != 0 and i + 1 < n and _rt.byte_at(p, i + 1) == 10:
            pairs += 1
        i += 1
    if s & 63 == 6:  # (bytes that are no character: the first ones, as CPython's decoder finds them)
        i = good
        while i < n:
            m = 1 if _rt.byte_at(p, i) < 0x80 else u8char(p, i, n)
            if m == 0:
                break
            i += m
        return -1 - i
    if s & 63 != 0:  # (a character the bytes end in: it waits for the next chunk, or ends the file)
        i = n - 1
        while _rt.byte_at(p, i) & 0xC0 == 0x80:
            i -= 1
        if final == 1:
            return -1 - i
        chars -= 1
    tail = n - i
    if nl & 2 == 0:
        return chars << 3 | tail
    cr = nl & 1
    lead = 0  # (a \r that waited begins the text)
    if cr == 1 and (final == 1 or i > 0):
        lead = 1
        cr = 0
        chars += 1
    if final == 0 and i > 0 and _rt.byte_at(p, i - 1) == 13:
        cr = 1  # (the \r, held back so that a \n the next chunk begins with joins it)
        chars -= 1
    if tr != 0:
        # each \r\n is one \n, as is a \r that waited before a \n this chunk begins with (the
        # \r\n counted all end before i: past it come only a waiting character's bytes)
        if lead == 1 and i - cr > 0 and _rt.byte_at(p, 0) == 10:
            chars -= 1
        chars -= pairs
    return chars << 3 | cr << 2 | tail


@_rt.unchecked
def pys_rt_utf8_fail(p: _rt.Ptr, n: int, i: int) -> None:
    # CPython's UnicodeDecodeError for the n bytes at p, whose first that are no character
    # begin at i (pys_rt_utf8_chunk's -1 - i)
    b = pys_str(p, n)
    end = u8bad(p, i, n)
    c = _rt.byte_at(p, i)
    why = "invalid start byte" if end == i + 1 and (c < 0xC2 or c > 0xF4) else "unexpected end of data" if end < 0 else "invalid continuation byte"
    decode_error(b, i, -end if end < 0 else end, 0, "strict", why, -1, 0, "")
