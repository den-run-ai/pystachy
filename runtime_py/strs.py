"""Strs: a part of the runtime written in the subset, which runtime.py names.

Sections:
    strs: concatenation and repetition (runtime.c's Str)
    strs: chr(), ord(), %c, items, byte slices and comparison
    strs by code point: items, slices, searches and cursors (runtime.c's text_*)

tools/split_runtime.py writes this docstring and the imports below it from its table of
sections; run it with --fix after adding a section or using a name of another part.
"""
import _rt

from runtime_py.text import (
    pys_str_count, pys_str_endswith, pys_str_find, pys_str_rfind, pys_str_startswith, uchar,
)
from runtime_py.lists import (
    pys_list_append, pys_list_new, slice_count, slice_lo, slice_step, span_hi, span_lo,
)
from runtime_py.descriptors import pys_str, u8_point


# ---------- strs: concatenation and repetition (runtime.c's Str) ----------
# A str is its header (length, cached dict hash, cached code-point count + 1 or 0) and its
# bytes with a NUL after them. A new one comes from pys_rt_raw, the collector's allocation that
# zeroes nothing: every byte of it is written here.


def pys_rt_raw(n: int) -> _rt.Ptr: ...


@_rt.unchecked
def str_bytes(s: str) -> _rt.Ptr:
    return _rt.offset(s, _rt.sizeof("Str"))


@_rt.unchecked
def text_cat_count(chars1: int, n: int, b: str) -> int:
    # the cached count of a str of n bytes and count chars1, followed by b, or 0 (unset). Cached
    # counts add, Unicode's too, as in the common ASCII append; but a leading continuation byte
    # can complete an invalid raw sequence at the seam
    if n == 0:
        return _rt.get(b, "Str.chars1") if len(b) != 0 else 1
    if len(b) == 0:
        return chars1
    if chars1 != 0 and _rt.get(b, "Str.chars1") != 0 and _rt.byte_at(str_bytes(b), 0) & 192 != 128:
        return chars1 + _rt.get(b, "Str.chars1") - 1
    return 0


@_rt.unchecked
def pys_str_add(a: str, b: str) -> str:
    s = pys_rt_raw(_rt.sizeof("Str") + len(a) + len(b) + 1)
    _rt.set(s, "Str.len", len(a) + len(b))
    _rt.set(s, "Str.dict_hash", 0)
    _rt.set(s, "Str.chars1", text_cat_count(_rt.get(a, "Str.chars1"), len(a), b))
    d = str_bytes(_rt.as_str(s))
    _rt.cpy(d, str_bytes(a), len(a))
    _rt.cpy(_rt.offset(d, len(a)), str_bytes(b), len(b))
    _rt.put_byte(d, len(a) + len(b), 0)
    return _rt.as_str(s)


def pys_bytes_add(a: str, b: str) -> str:
    return pys_str_add(a, b)


@_rt.unchecked
def cat_put(w: _rt.Ptr, s: str) -> _rt.Ptr:
    # s's bytes at w, and the address after them
    _rt.cpy(w, str_bytes(s), len(s))
    return _rt.offset(w, len(s))


@_rt.unchecked
def pys_str_cat(n: int, a: str, b: str, c: str, d: str, e: str, f: str, g: str, h: str) -> str:
    # the first n of its eight strs, joined: one allocation for an f-string's or a chained +'s parts
    total = 0
    chars1 = 1
    if n > 0:
        chars1 = text_cat_count(chars1, total, a)
        total += len(a)
    if n > 1:
        chars1 = text_cat_count(chars1, total, b)
        total += len(b)
    if n > 2:
        chars1 = text_cat_count(chars1, total, c)
        total += len(c)
    if n > 3:
        chars1 = text_cat_count(chars1, total, d)
        total += len(d)
    if n > 4:
        chars1 = text_cat_count(chars1, total, e)
        total += len(e)
    if n > 5:
        chars1 = text_cat_count(chars1, total, f)
        total += len(f)
    if n > 6:
        chars1 = text_cat_count(chars1, total, g)
        total += len(g)
    if n > 7:
        chars1 = text_cat_count(chars1, total, h)
        total += len(h)
    s = pys_rt_raw(_rt.sizeof("Str") + total + 1)
    _rt.set(s, "Str.len", total)
    _rt.set(s, "Str.dict_hash", 0)
    _rt.set(s, "Str.chars1", chars1)
    w = str_bytes(_rt.as_str(s))
    if n > 0:
        w = cat_put(w, a)
    if n > 1:
        w = cat_put(w, b)
    if n > 2:
        w = cat_put(w, c)
    if n > 3:
        w = cat_put(w, d)
    if n > 4:
        w = cat_put(w, e)
    if n > 5:
        w = cat_put(w, f)
    if n > 6:
        w = cat_put(w, g)
    if n > 7:
        w = cat_put(w, h)
    _rt.put_byte(w, 0, 0)
    return _rt.as_str(s)


@_rt.unchecked
def pys_str_mul(a: str, n: int) -> str:
    # a * n, as CPython's _PyBytes_Repeat: one byte is a fill, else the copied prefix doubles,
    # log2(n) copies rather than n
    if n < 0 or len(a) == 0:
        n = 0
    if n != 0 and len(a) > _rt.sdiv(9223372036854775807, n):
        raise OverflowError("repeated string is too long")
    if len(a) * n > 9223372036854775743:
        raise MemoryError
    m = len(a) * n
    k = len(a)
    s = pys_rt_raw(_rt.sizeof("Str") + m + 1)
    _rt.set(s, "Str.len", m)
    _rt.set(s, "Str.dict_hash", 0)
    d = str_bytes(_rt.as_str(s))
    _rt.put_byte(d, m, 0)
    chars1 = 0
    if n == 0:
        chars1 = 1
    elif _rt.get(a, "Str.chars1") != 0 and (n == 1 or _rt.byte_at(str_bytes(a), 0) & 192 != 128):
        chars1 = (_rt.get(a, "Str.chars1") - 1) * n + 1
    _rt.set(s, "Str.chars1", chars1)
    if k == 1:
        _rt.fill(d, _rt.byte_at(str_bytes(a), 0), m)
    elif m != 0:
        _rt.cpy(d, str_bytes(a), k)
        while k < m:
            c = k if k < m - k else m - k
            _rt.cpy(_rt.offset(d, k), d, c)
            k += c
    return _rt.as_str(s)


def pys_bytes_mul(a: str, n: int) -> str:
    return pys_str_mul(a, n)


# ---------- strs: chr(), ord(), %c, items, byte slices and comparison ----------
# A str holds bytes; these work on them, as bytes objects' do. The code-point indexing of str
# (pys_text_get, pys_text_slice) is runtime.c's, with its position hints. A 1-byte str is the
# one str of its byte (pys_rt_byte1) and an empty slice the one empty str (pys_rt_str0), so that
# the parts of ",,,".split(",") are no new strs. Both are in runtime.py's own storage (statics),
# which the collector skips as it skips a literal: they hold no address. Nothing writes a str in
# place but what made it, except the cache of its hash and of its count of code points, which
# its bytes determine


@_rt.unchecked
def pys_rt_byte1(c: int) -> str:
    # the str of byte c: four words at 4 * c of ch1, its header (its length, 1, its cached hash and
    # its count of code points + 1) and its bytes c and NUL, made at its first use
    s = _rt.at(_rt.static("ch1", 1024), (c & 255) * 4)
    if _rt.get(s, "Str.len") == 0:
        _rt.set(s, "Str.chars1", 2)
        _rt.put_byte(_rt.offset(s, _rt.sizeof("Str")), 0, c & 255)
        _rt.set(s, "Str.len", 1)
    return _rt.as_str(s)


def pys_rt_str0() -> str:
    # the empty str: a header of zeros (its count of code points, unknown) and its NUL
    return _rt.as_str(_rt.static("str0", 4))
def pys_rt_ord_error(n: int) -> None: ...


@_rt.unchecked
def utf8_wide(c: int) -> str:
    # code point c, 128 or more, in UTF-8: utf8() without its chr(), which is pys_chr
    n = 2 if c < 2048 else 3 if c < 65536 else 4
    r = _rt.str_new(n)
    _rt.str_put(r, 0, (c >> 6 * (n - 1)) | (65280 >> n & 255))
    for i in range(1, n):
        _rt.str_put(r, i, 128 | (c >> 6 * (n - 1 - i) & 63))
    return _rt.str_done(r)


@_rt.unchecked
def pys_chr(c: int) -> str:
    # below 256 the byte itself (str holds bytes); above, UTF-8
    if c < 0 or c > 1114111:
        raise ValueError("chr() arg not in range(0x110000)")
    if c > 255:
        return utf8_wide(c)
    return pys_rt_byte1(c)


@_rt.unchecked
def pys_ord(s: str) -> int:
    # a byte, or one UTF-8 encoded character
    n = len(s)
    if n != 0:
        r = uchar(s, 0, n)
        if r & 7 == n:
            return r >> 3
    m = 0
    i = 0
    while i < n:
        i += uchar(s, i, n) & 7
        m += 1
    pys_rt_ord_error(m)
    return -1  # (not reached)


@_rt.unchecked
def pys_pct_char(s: str) -> str:
    # "%c" % s: s must be one character, as for ord()
    if len(s) == 0 or uchar(s, 0, len(s)) & 7 != len(s):
        raise TypeError("%c requires int or char")
    return s


@_rt.unchecked
def pys_pct_chr(c: int) -> str:
    # "%c" % i: the character, UTF-8 encoded also below 256 (unlike chr())
    if c < 0 or c > 1114111:
        raise OverflowError("%c arg not in range(0x110000)")
    return pys_rt_byte1(c) if c < 128 else utf8_wide(c)


@_rt.unchecked
def pys_str_get(s: str, i: int) -> str:
    n = len(s)
    if i < 0:
        i += n
    if i < 0 or i >= n:
        raise IndexError("string index out of range")
    return pys_rt_byte1(_rt.byte_at(str_bytes(s), i))


@_rt.unchecked
def pys_bytes_get(s: str, i: int) -> int:
    # b[i] of a bytes object: an int
    n = len(s)
    if i < 0:
        i += n
    if i < 0 or i >= n:
        raise IndexError("index out of range")
    return _rt.byte_at(str_bytes(s), i)


@_rt.unchecked
def short_slice(s: str, lo: int, n: int) -> str:
    # a slice of n bytes, 0 or 1, from lo (unread for 0, which may be past either end)
    return pys_rt_byte1(_rt.byte_at(str_bytes(s), lo)) if n != 0 else pys_rt_str0()


@_rt.unchecked
def pys_str_slice(s: str, lo: int, hi: int) -> str:
    # all of s is s itself, as in CPython: s[:], a strip that strips nothing
    lo = span_lo(lo, len(s))
    hi = span_hi(hi, len(s))
    if hi < lo:
        hi = lo
    n = hi - lo
    if n == len(s):
        return s
    if n < 2:
        return short_slice(s, lo, n)
    return pys_str(_rt.offset(str_bytes(s), lo), n)


@_rt.unchecked
def pys_str_slice_step(s: str, lo: int, hi: int, st: int) -> str:
    # s[lo:hi:st], over bytes as s[lo:hi] is
    st = slice_step(st)
    lo = slice_lo(lo, st, len(s))
    n = slice_count(lo, hi, st, len(s))
    if st == 1 and n == len(s):
        return s
    if n < 2:
        return short_slice(s, lo, n)
    if st == 1:
        return pys_str(_rt.offset(str_bytes(s), lo), n)
    r = pys_rt_raw(_rt.sizeof("Str") + n + 1)
    _rt.set(r, "Str.len", n)
    _rt.set(r, "Str.dict_hash", 0)
    d = str_bytes(_rt.as_str(r))
    p = str_bytes(s)
    j = lo
    bits = 0
    for i in range(n):
        # (j steps past the slice's last byte once, so it wraps rather than checks)
        c = _rt.byte_at(p, j)
        _rt.put_byte(d, i, c)
        bits |= c
        j = _rt.wrap_add(j, st)
    _rt.put_byte(d, n, 0)
    _rt.set(r, "Str.chars1", n + 1 if bits < 128 else 0)
    return _rt.as_str(r)


def pys_bytes_slice(s: str, lo: int, hi: int) -> str:
    return pys_str_slice(s, lo, hi)


def pys_bytes_slice_step(s: str, lo: int, hi: int, st: int) -> str:
    return pys_str_slice_step(s, lo, hi, st)


@_rt.unchecked
def pys_str_eq(a: str, b: str) -> int:
    if _rt.addr(a) == _rt.addr(b):
        return 1
    if len(a) != len(b):
        return 0
    return 1 if _rt.cmp(str_bytes(a), str_bytes(b), len(a)) == 0 else 0


@_rt.unchecked
def pys_str_cmp(a: str, b: str) -> int:
    # memcmp's order of the bytes, then the shorter first
    c = _rt.cmp(str_bytes(a), str_bytes(b), len(a) if len(a) < len(b) else len(b))
    if c != 0:
        return c
    return (1 if len(a) > len(b) else 0) - (1 if len(a) < len(b) else 0)


# ---------- strs by code point: items, slices, searches and cursors (runtime.c's text_*) ----------
# Outside runtime mode a str's items, slices and searches count code points (TEXT_OPS). A str
# caches its count (chars1, 0 until pys_text_len counts it, whose ASCII runs runtime.c reads a word
# at a time). An ASCII str's byte offsets are its indices. Another's last position reached, a byte
# offset and its code point's index, is a hint in a table of runtime.c's (pys_rt_text_hint gives
# its slot, for a static's address), so that nearby items, slices and searches walk from there.
# The table is weak: the collector clears it, and so does an append in place (pys_str_iadd).
# pys_rt_text_probe counts the steps of a walk for tools/unicodeprobe.c, which calls
# pys_rt_text_offset and pys_rt_text_tail too; else it is nothing.


def pys_rt_text_hint(s: str) -> _rt.Ptr: ...
def pys_rt_text_probe() -> None: ...


@_rt.inline
@_rt.unchecked
def text_hint(s: str) -> _rt.Ptr:
    # s's hint, which starts at its first character where the slot held another str's
    h = pys_rt_text_hint(s)
    if _rt.addr(_rt.getp(h, "TextHint.s")) != _rt.addr(s):
        _rt.setp(h, "TextHint.s", _rt.ptr(_rt.addr(s)))
        _rt.set(h, "TextHint.byte", 0)
        _rt.set(h, "TextHint.point", 0)
    return h


@_rt.unchecked
def text_before(s: str, at: int) -> int:
    # the byte offset of the character before byte offset at, a character's boundary above 0
    p = str_bytes(s)
    if _rt.byte_at(p, at - 1) < 128:
        return at - 1
    start = at - 1
    for _ in range(3):  # (back over at most 3 continuation bytes: a fixed count, which unrolls)
        if start == 0 or _rt.byte_at(p, start) & 192 != 128:
            break
        start -= 1
    return start if u8_point(_rt.offset(p, start), at - start) & 7 == at - start else at - 1


@_rt.unchecked
def pys_rt_text_offset(s: str, n: int) -> int:
    # the byte offset of code point n of a counted s, 0 <= n <= its count
    if _rt.get(s, "Str.chars1") == len(s) + 1 or n == 0:
        return n
    count = _rt.get(s, "Str.chars1") - 1
    if n == count:
        return len(s)  # (the default ends of searches and slices keep an interior hint)
    h = text_hint(s)
    at = _rt.get(h, "TextHint.byte")
    point = _rt.get(h, "TextHint.point")
    distance = point - n if point > n else n - point
    if n < distance:
        at = 0
        point = 0
        distance = n
    if count - n < distance:
        at = len(s)
        point = count
    while point < n:
        pys_rt_text_probe()
        at += u8_point(_rt.offset(str_bytes(s), at), len(s) - at) & 7
        point += 1
    while point > n:
        pys_rt_text_probe()
        at = text_before(s, at)
        point -= 1
    _rt.set(h, "TextHint.byte", at)
    _rt.set(h, "TextHint.point", point)
    return at


@_rt.unchecked
def text_index(s: str, at: int) -> int:
    # the code-point index at byte offset at, a character's boundary of a counted s (rounded up
    # for a needle of raw invalid bytes)
    if _rt.get(s, "Str.chars1") == len(s) + 1 or at == 0:
        return at
    count = _rt.get(s, "Str.chars1") - 1
    if at == len(s):
        return count
    h = text_hint(s)
    byte = _rt.get(h, "TextHint.byte")
    point = _rt.get(h, "TextHint.point")
    distance = byte - at if byte > at else at - byte
    if at < distance:
        byte = 0
        point = 0
        distance = at
    if len(s) - at < distance:
        byte = len(s)
        point = count
    while byte < at:
        pys_rt_text_probe()
        byte += u8_point(_rt.offset(str_bytes(s), byte), len(s) - byte) & 7
        point += 1
    while byte > at:
        pys_rt_text_probe()
        before = text_before(s, byte)
        if before < at:
            break
        byte = before
        point -= 1
    _rt.set(h, "TextHint.byte", byte)
    _rt.set(h, "TextHint.point", point)
    return point


@_rt.unchecked
def text_char(s: str, at: int) -> str:
    # the character at byte offset at, a str of its own: one byte's is runtime.c's one str of it
    k = u8_point(_rt.offset(str_bytes(s), at), len(s) - at) & 7
    r = pys_rt_byte1(_rt.byte_at(str_bytes(s), at)) if k == 1 else pys_str(_rt.offset(str_bytes(s), at), k)
    _rt.set(r, "Str.chars1", 2)
    return r


@_rt.unchecked
def pys_text_chr(c: int) -> str:
    if c < 0 or c > 1114111:
        raise ValueError("chr() arg not in range(0x110000)")
    r = pys_rt_byte1(c) if c < 128 else utf8_wide(c)
    _rt.set(r, "Str.chars1", 2)
    return r


@_rt.unchecked
def pys_text_get(s: str, i: int) -> str:
    n = pys_text_len(s)
    if i < 0:
        i += n
    if i < 0 or i >= n:
        raise IndexError("string index out of range")
    if _rt.get(s, "Str.chars1") == len(s) + 1:
        return pys_rt_byte1(_rt.byte_at(str_bytes(s), i))
    return text_char(s, pys_rt_text_offset(s, i))


@_rt.unchecked
def pys_text_ord_at(s: str, i: int) -> int:
    # ord(s[i])
    n = pys_text_len(s)
    if i < 0:
        i += n
    if i < 0 or i >= n:
        raise IndexError("string index out of range")
    if _rt.get(s, "Str.chars1") == len(s) + 1:
        return _rt.byte_at(str_bytes(s), i)
    at = pys_rt_text_offset(s, i)
    return u8_point(_rt.offset(str_bytes(s), at), len(s) - at) >> 3


@_rt.unchecked
def pys_text_at(s: str, at: int) -> str:
    # the character at linear iteration's byte cursor, always a character's boundary
    if at < 0 or at >= len(s):
        raise IndexError("string index out of range")
    c = _rt.byte_at(str_bytes(s), at)
    if c < 128:
        return pys_rt_byte1(c)
    return text_char(s, at)


@_rt.unchecked
def pys_text_next(s: str, at: int) -> int:
    if at < 0 or at >= len(s):
        raise IndexError("string index out of range")
    if _rt.byte_at(str_bytes(s), at) < 128:
        return at + 1
    return at + (u8_point(_rt.offset(str_bytes(s), at), len(s) - at) & 7)


@_rt.unchecked
def pys_text_prev(s: str, at: int) -> int:
    if at == 0:
        return -1  # (an exhausted reverse iterator)
    if at < 0 or at > len(s):
        raise IndexError("string index out of range")
    return text_before(s, at)


@_rt.unchecked
def pys_text_slice(s: str, lo: int, hi: int) -> str:
    n = pys_text_len(s)
    lo = span_lo(lo, n)
    hi = span_hi(hi, n)
    if hi < lo:
        hi = lo
    r = pys_str_slice(s, pys_rt_text_offset(s, lo), pys_rt_text_offset(s, hi))
    _rt.set(r, "Str.chars1", hi - lo + 1)
    return r


@_rt.unchecked
def text_selected(i: int, lo: int, st: int, n: int) -> bool:
    # is code point i among the n of [lo::st]
    if st > 0:
        return i >= lo and _rt.udiv(i - lo, st) < n and _rt.udiv(i - lo, st) * st == i - lo
    return i <= lo and _rt.udiv(lo - i, -st) < n and _rt.udiv(lo - i, -st) * -st == lo - i


@_rt.unchecked
def pys_text_slice_step(s: str, lo: int, hi: int, st: int) -> str:
    count = pys_text_len(s)
    st = slice_step(st)
    lo = slice_lo(lo, st, count)
    n = slice_count(lo, hi, st, count)
    if n == 0:
        return pys_rt_str0()
    if st == 1:
        return pys_text_slice(s, lo, lo + n)
    if count == len(s):
        return pys_str_slice_step(s, lo, hi, st)
    # Two linear passes: the exact number of bytes, then the selected characters. A negative step
    # fills from the end, without reversing a UTF-8 sequence
    p = str_bytes(s)
    m = 0
    chars1 = n + 1
    at = 0
    i = 0
    while at < len(s):
        k = u8_point(_rt.offset(str_bytes(s), at), len(s) - at) & 7
        if text_selected(i, lo, st, n):
            m += k
            # (raw bytes of a malformed sequence may join into a valid one at a new seam: only
            # whole characters keep the count)
            if k == 1 and _rt.byte_at(p, at) >= 128:
                chars1 = 0
        at += k
        i += 1
    r = pys_rt_raw(_rt.sizeof("Str") + m + 1)
    _rt.set(r, "Str.len", m)
    _rt.set(r, "Str.dict_hash", 0)
    _rt.set(r, "Str.chars1", chars1)
    d = str_bytes(_rt.as_str(r))
    out = 0 if st > 0 else m
    at = 0
    i = 0
    while at < len(s):
        k = u8_point(_rt.offset(str_bytes(s), at), len(s) - at) & 7
        if text_selected(i, lo, st, n):
            if st < 0:
                out -= k
            _rt.cpy(_rt.offset(d, out), _rt.offset(p, at), k)
            if st > 0:
                out += k
        at += k
        i += 1
    _rt.put_byte(d, m, 0)
    return _rt.as_str(r)


@_rt.unchecked
def text_lo(st: int, n: int) -> int:
    # a search's start within 0.., and text_hi its end within 0..n: unlike a slice's, a start
    # past the end does not match an empty needle
    if st < 0:
        st += n
        if st < 0:
            return 0
    return st


@_rt.unchecked
def text_hi(en: int, n: int) -> int:
    if en > n:
        return n
    return text_lo(en, n)


@_rt.unchecked
def pys_text_find(s: str, p: str, st: int, en: int) -> int:
    n = pys_text_len(s)
    st = text_lo(st, n)
    en = text_hi(en, n)
    if st > en:
        return -1
    at = pys_str_find(s, p, pys_rt_text_offset(s, st), pys_rt_text_offset(s, en))
    return -1 if at < 0 else text_index(s, at)


@_rt.unchecked
def pys_text_rfind(s: str, p: str, st: int, en: int) -> int:
    n = pys_text_len(s)
    st = text_lo(st, n)
    en = text_hi(en, n)
    if st > en:
        return -1
    at = pys_str_rfind(s, p, pys_rt_text_offset(s, st), pys_rt_text_offset(s, en))
    return -1 if at < 0 else text_index(s, at)


@_rt.unchecked
def pys_text_index(s: str, p: str, st: int, en: int) -> int:
    at = pys_text_find(s, p, st, en)
    if at < 0:
        raise ValueError("substring not found")
    return at


@_rt.unchecked
def pys_text_rindex(s: str, p: str, st: int, en: int) -> int:
    at = pys_text_rfind(s, p, st, en)
    if at < 0:
        raise ValueError("substring not found")
    return at


@_rt.unchecked
def pys_text_count(s: str, p: str, st: int, en: int) -> int:
    n = pys_text_len(s)
    st = text_lo(st, n)
    en = text_hi(en, n)
    if st > en:
        return 0
    if len(p) == 0:
        return en - st + 1
    return pys_str_count(s, p, pys_rt_text_offset(s, st), pys_rt_text_offset(s, en))


@_rt.noinline
@_rt.unchecked
def pys_rt_text_tail(s: str, p: str, st: int, en: int, end: int) -> int:
    # startswith (end 0) or endswith (1) within bounds other than all of s: out of line, so that
    # LLVM inlines a call with the default bounds, whose test then folds away
    n = pys_text_len(s)
    st = text_lo(st, n)
    en = text_hi(en, n)
    if st > en:
        return 0
    a = pys_rt_text_offset(s, st)
    b = pys_rt_text_offset(s, en)
    return pys_str_endswith(s, p, a, b) if end != 0 else pys_str_startswith(s, p, a, b)


@_rt.unchecked
def pys_text_startswith(s: str, p: str, st: int, en: int) -> int:
    # (start 0 and an end at or past the byte length are all of s, whose code points need no
    # count: s.upper().startswith("L"), #1301)
    if st == 0 and en >= len(s):
        return pys_str_startswith(s, p, 0, len(s))
    return pys_rt_text_tail(s, p, st, en, 0)


@_rt.unchecked
def pys_text_endswith(s: str, p: str, st: int, en: int) -> int:
    if st == 0 and en >= len(s):
        return pys_str_endswith(s, p, 0, len(s))
    return pys_rt_text_tail(s, p, st, en, 1)


@_rt.unchecked
def pys_text_list(s: str) -> _rt.Ptr:
    # list(s): its characters
    l = pys_list_new(pys_text_len(s))
    at = 0
    while at < len(s):
        k = u8_point(_rt.offset(str_bytes(s), at), len(s) - at) & 7
        pys_list_append(l, _rt.addr(text_char(s, at)))
        at += k
    return l


@_rt.unchecked
def pys_str_list(s: str) -> _rt.Ptr:
    # list(s) in runtime mode: its bytes, a str of each
    l = pys_list_new(len(s))
    for i in range(len(s)):
        pys_list_append(l, _rt.addr(pys_rt_byte1(_rt.byte_at(str_bytes(s), i))))
    return l


# ---- the scans that read a word at a time: the count of code points and the byte scans. A
# word at any alignment is 8 bytes copied to the frame (_rt.words), which LLVM makes one load,
# as runtime.c's memcpy was


def pys_rt_bytescan_word() -> None: ...
def pys_rt_bytescan_byte() -> None: ...


@_rt.unchecked
def ascii_end(p: _rt.Ptr, i: int, n: int) -> int:
    # the first index from i of a byte of 128 or more in p[:n], or n: 32 bytes at a time, which
    # LLVM vectorizes
    w = _rt.words(4)
    while i + 32 <= n:
        _rt.cpy(w, _rt.offset(p, i), 32)
        if (_rt.word(w, 0) | _rt.word(w, 1) | _rt.word(w, 2) | _rt.word(w, 3)) & -9187201950435737472 != 0:
            break
        i += 32
    while i < n and _rt.byte_at(p, i) < 128:
        i += 1
    return i


@_rt.unchecked
def pys_text_len(s: str) -> int:
    # len(s) in code points, counted once: an ASCII run is a code point per byte, as u8_point
    # reads it
    if _rt.get(s, "Str.chars1") == 0:
        p = str_bytes(s)
        m = len(s)
        n = 0
        i = 0
        while i < m:
            j = ascii_end(p, i, m)
            n += j - i
            i = j
            if i < m:
                i += u8_point(_rt.offset(p, i), m - i) & 7
                n += 1
        _rt.set(s, "Str.chars1", n + 1)
    return _rt.get(s, "Str.chars1") - 1


@_rt.unchecked
def pys_rt_byte_scan(p: _rt.Ptr, i: int, end: int, first: int, second: int, below: int) -> int:
    # the first index from i of a byte in p[:end] that is first or second or below below, or end.
    # Eight bytes are skipped only once all are shown ordinary: the copy reads only within
    # [i, end), neither a NUL terminator nor allocation padding. A matching word is refined in
    # byte order, as subtraction can mark neighboring lanes through borrowing, and the same code
    # must hold on little- and big-endian targets (tools/bytescanprobe.c checks every alignment)
    if below <= 128 and end - i >= 8:
        ones = 72340172838076673  # (0x0101010101010101)
        highs = -9187201950435737472  # (0x8080808080808080)
        a = _rt.wrap_mul(ones, first)
        b = _rt.wrap_mul(ones, second)
        low = _rt.wrap_mul(ones, below)
        w = _rt.words(1)
        while True:
            _rt.cpy(w, _rt.offset(p, i), 8)
            v = _rt.word(w, 0)
            pys_rt_bytescan_word()
            x = v ^ a
            y = v ^ b
            if (_rt.wrap_sub(x, ones) & (x ^ -1) | _rt.wrap_sub(y, ones) & (y ^ -1) | _rt.wrap_sub(v, low) & (v ^ -1)) & highs != 0:
                break
            i += 8
            if end - i < 8:
                break
    while i < end:
        c = _rt.byte_at(p, i)
        pys_rt_bytescan_byte()
        if c == first or c == second or c < below:
            break
        i += 1
    return i


@_rt.unchecked
def pys_bytes_scan(s: str, start: int, end: int, first: int, second: int, below: int) -> int:
    if start < 0 or end < start:
        raise IndexError("byte scan out of range")
    if _rt.null(s):
        raise TypeError("object of type 'NoneType' has no len()")
    if end > len(s):
        raise IndexError("byte scan out of range")
    if _rt.ult(255, first) or _rt.ult(255, second) or _rt.ult(256, below):
        raise ValueError("invalid byte scan predicate")
    return pys_rt_byte_scan(str_bytes(s), start, end, first, second, below)
