"""Text: a part of the runtime written in the subset, which runtime.py names.

Sections:
    str methods
    os.path: posixpath's string functions
    dict hashing
    int and its text: str(i) and int(s, base)
    formatting: f"{x:spec}"

tools/split_runtime.py writes this docstring and the imports below it from its table of
sections; run it with --fix after adding a section or using a name of another part.
"""
import math

import _rt

from runtime_py.descriptors import (
    buf_done, buf_open, put_char, pys_rt_put, pys_rt_repr_str, pys_str,
)
from runtime_py.strs import pys_text_len, str_bytes, utf8_wide


# ---------- str methods ----------
# A str is a length and its bytes (UTF-8). _rt.byte reads one without making a 1-char str, and
# _rt.str_new/str_put/copy/str_done build a new str in place, where runtime.c used memcpy, memmem
# and its Buf. Case mapping, the is*() tests and whitespace know only ASCII, as in runtime.c.


def adj_start(st: int, n: int) -> int:
    # CPython's ADJUST_INDICES, for s[st:en] in the search methods (adj_end: the end)
    if st < 0:
        st += n
        if st < 0:
            st = 0
    return st


def adj_end(en: int, n: int) -> int:
    if en > n:
        return n
    if en < 0:
        en += n
        if en < 0:
            en = 0
    return en


def match(h: str, i: int, n: str) -> bool:
    # whether n occurs in h at i, which leaves room for it, given that its first byte does: byte by
    # byte while it is short, else memcmp. (A wrapping add, as byte() checks the index anyway: match
    # and scan stay small enough for LLVM to inline into both search loops.)
    m = len(n)
    if m > 8:
        return _rt.same(h, i, n, 0, m)
    for j in range(1, m):
        if _rt.byte(h, _rt.wrap_add(i, j)) != _rt.byte(n, j):
            return False
    return True


def scan(s: str, c: int, i: int, n: int) -> int:
    # the first k in [i, n) where byte k of s is c, or -1: inline over 8 bytes (dense candidates),
    # then memchr (sparse ones). (Scans are range loops, which step with an nsw add where a while
    # loop's += is checked; byte()'s index check stays, as LLVM cannot tell that n <= len(s).)
    stop = _rt.wrap_add(i, 8)
    if stop > n:
        stop = n
    for k in range(i, stop):
        if _rt.byte(s, k) == c:
            return k
    return _rt.find_byte(s, c, stop, n) if stop < n else -1


def scan_ws(s: str, i: int, n: int, want: bool) -> int:
    # the first k in [i, n) where the character at k is whitespace (want) or not, or n. (The
    # index steps by a character's 1 to 4 bytes within s: wrapping adds, which cannot overflow,
    # here and in the other character loops below. Each loop tests an ASCII byte itself, and
    # calls wsat() and its kin, which LLVM does not inline, only for a non-ASCII one, as
    # runtime.c's ws() calls uws())
    k = i
    while k < n:
        c = _rt.byte(s, k)
        w = (1 if ws(c) else -1) if c < 128 else wsat(s, k, n)
        if (w > 0) == want:
            return k
        k = _rt.wrap_add(k, w) if w > 0 else _rt.wrap_sub(k, w)
    return n


def search(h: str, n: str, st: int, en: int) -> int:
    # the first i from st on where n occurs in h[:en], or -1. One byte goes to memchr, as runtime.c's
    # memmem sent it, not to seek()'s inline scan, whose exit mispredicts where the gaps between hits
    # vary (a loop of finds over the fields of CSV lines, lines, tags). (Here, not in seek(), which
    # in and count call for every search: a test there costs a short in 8% under the JIT)
    if len(n) == 1:
        return _rt.find_byte(h, _rt.byte(n, 0), st, en) if st < en else -1
    i = seek(h, n, st, en, st)
    return -2 - i if i < -1 else i


def seek(h: str, n: str, i: int, en: int, st: int) -> int:
    # search() from i, but -2 - k where memmem found k, in a loop over the occurrences that began
    # at st (again()). The next occurrence of n's first byte (scan), checked. A failed candidate
    # costs toll(len(n)) bytes of memmem's work; once failed candidates have cost more than the
    # bytes passed (and 64), memmem takes over for a stretch (stretch()), which is linear: the work
    # stays below about twice the text's length (Go's strings.Index makes a similar cutover). A
    # first byte as common as each "<" of HTML for "</span>" thus goes to memmem soon, as runtime.c
    # did, and a rare one stays with memchr, which is much faster there
    m = len(n)
    if m == 0:
        return i if i <= en else -1
    first = _rt.byte(n, 0)
    last = en - m  # the last place n can start
    paid = i - 64  # where the failed candidates' cost has reached: once past one, memmem
    while i <= last:
        k = scan(h, first, i, last + 1)
        if k < 0 or match(h, k, n):
            return k
        paid += toll(m)
        i = k + 1
        if paid > k:
            i = stretch(h, n, i, en, st)
            if i < 0:
                return i
            paid = i - 64
    return -1


def toll(m: int) -> int:
    # the cost of a failed candidate for a needle of m bytes, in bytes of memmem's work: memmem
    # skips about m - 1 bytes a step, and a candidate's scan, call and check cost about as much as
    # its steps over 12 times that where candidates are evenly spaced; at the irregular distances
    # of real text they mispredict, and 20 times that keeps the most text near memmem's time (a
    # sweep over real HTML and prose, docs/runtime-in-subset.md 2.10). It covers the up to m
    # comparisons too. (Wrapping, as m is a str's length, far below 2**59: LLVM computes toll()
    # and reach() at the start of every search, where overflow tests would cost each call.)
    return _rt.wrap_mul(_rt.wrap_sub(m, 1), 20)


def reach(i: int, st: int, m: int) -> int:
    # where a stretch of memmem from i ends, for a needle of m bytes: as far again as from st, but
    # at least 16 * m + 256 bytes on, as each stretch costs memmem a setup and seek() a candidate,
    # which can take m bytes each
    d = _rt.wrap_add(_rt.wrap_mul(m, 16), 256)
    return i + (i - st if i - st > d else d)


def stretch(h: str, n: str, i: int, en: int, st: int) -> int:
    # memmem from i to reach(): -2 - k where it found k, else -1 at the end, or where seek() counts
    # the candidates again. A loop over the occurrences goes on from each one memmem found, so a
    # dense text sees few such restarts, and a few tags before long paragraphs do not keep the
    # paragraphs from memchr
    m = len(n)
    stop = reach(i, st, m)
    if stop > en - m:
        k = _rt.find_sub(h, n, i, en)
        return -2 - k if k >= 0 else -1
    k = _rt.find_sub(h, n, i, stop + m - 1)
    return -2 - k if k >= 0 else stop


def again(h: str, n: str, i: int, en: int, st: int, dense: bool) -> int:
    # the next seek() of a loop over the occurrences of n that began at st: a stretch of memmem
    # first where memmem found the last one (dense)
    if dense:
        i = stretch(h, n, i, en, st)
        if i < 0:
            return i
    return seek(h, n, i, en, st)


def rsearch(h: str, n: str, st: int, en: int) -> int:
    # the last i from st on where n occurs in h[:en], or -1: runtime.c's loop, right to left,
    # with memcmp, which LLVM expands where the needle is a constant
    m = len(n)
    for k in range(en - m, st - 1, -1):
        if _rt.same(h, k, n, 0, m):
            return k
    return -1


def pys_str_find(h: str, n: str, st: int, en: int) -> int:
    st = adj_start(st, len(h))
    en = adj_end(en, len(h))
    if en - st < len(n):
        return -1
    return search(h, n, st, en)


def pys_str_rfind(h: str, n: str, st: int, en: int) -> int:
    return rsearch(h, n, adj_start(st, len(h)), adj_end(en, len(h)))


def pys_str_index(h: str, n: str, st: int, en: int) -> int:
    i = pys_str_find(h, n, st, en)
    if i < 0:
        raise ValueError("substring not found")
    return i


def pys_str_rindex(h: str, n: str, st: int, en: int) -> int:
    i = pys_str_rfind(h, n, st, en)
    if i < 0:
        raise ValueError("substring not found")
    return i


def pys_str_count(h: str, n: str, st: int, en: int) -> int:
    st = adj_start(st, len(h))
    en = adj_end(en, len(h))
    m = len(n)
    if en - st < m:
        return 0
    if m == 0:
        return en - st + 1
    first = _rt.byte(n, 0)
    c = 0
    if m == 1:
        # memchr from each occurrence to the next, 16 occurrences at a time, but an inline scan
        # (scan()) for the next 16 where those came within 4 bytes of each other on average: a call
        # for each is slow where they are that dense, and an inline scan mispredicts its exit at
        # each "<" of HTML
        k = _rt.find_byte(h, first, st, en)
        dense = False
        while k >= 0:
            j = k
            t = c + 16
            if dense:
                while k >= 0 and c < t:
                    c += 1
                    k = scan(h, first, k + 1, en)
            else:
                while k >= 0 and c < t:
                    c += 1
                    k = _rt.find_byte(h, first, k + 1, en)
            dense = k - j < 64
        return c
    # seek()'s loop, counting, without a call per occurrence
    last = en - m
    i = st
    while i <= last:
        paid = i - 64
        while True:
            if i > last:
                return c
            k = scan(h, first, i, last + 1)
            if k < 0:
                return c
            if match(h, k, n):
                c += 1
                i = k + m
            else:
                paid += toll(m)
                i = k + 1
                if paid > k:
                    break
        # stretch()'s memmem, from each occurrence it finds, then the candidates again
        while True:
            stop = reach(i, st, m)
            k = _rt.find_sub(h, n, i, en if stop > last else stop + m - 1)
            if k < 0:
                break
            c += 1
            i = k + m
        if stop > last:
            return c
        i = stop
    return c


def pys_str_contains(h: str, n: str) -> int:
    return 1 if len(n) <= len(h) and seek(h, n, 0, len(h), 0) != -1 else 0


def tail(s: str, p: str, st: int, en: int, end: bool) -> int:
    # CPython's tailmatch: s[st:en] starts (or ends) with p
    st = adj_start(st, len(s))
    en = adj_end(en, len(s))
    if en - len(p) < st:
        return 0
    return 1 if _rt.same(s, en - len(p) if end else st, p, 0, len(p)) else 0


def pys_str_startswith(s: str, p: str, st: int, en: int) -> int:
    return tail(s, p, st, en, False)


def pys_str_endswith(s: str, p: str, st: int, en: int) -> int:
    return tail(s, p, st, en, True)


def pys_str_replace(s: str, a: str, b: str) -> str:
    return replaced(s, a, b, -1) if len(a) > 0 else interleaved(s, b, -1)


def pys_str_replace_count(s: str, a: str, b: str, count: int) -> str:
    return replaced(s, a, b, count) if len(a) > 0 else interleaved(s, b, count)


def interleaved(s: str, b: str, count: int) -> str:
    # s.replace("", b, count), as CPython makes it: b before each of the first count characters,
    # and after the last one too where count is negative or more than their number. A character
    # is what uchar reads (bytes.replace() puts b between bytes: replaced()). An ASCII byte, and
    # a b of one byte, is a store, not a copy
    n = len(s)
    if count == 0:
        return s
    if count < 0 or count > n:
        count = n + 1  # (at least the places b can go)
    k = 0  # b goes before each of the k characters of s[:end], then once more at end
    end = 0
    while end < n and k < count - 1:
        end += 1 if _rt.byte(s, end) < 128 else uchar(s, end, n) & 7
        k += 1
    lb = len(b)
    c = _rt.byte(b, 0) if lb == 1 else 0
    r = _rt.str_new(n + (k + 1) * lb)
    at = 0
    i = 0
    while i < end:
        if lb == 1:
            _rt.str_put(r, at, c)
        elif lb > 1:
            _rt.copy(r, at, b, 0, lb)
        at += lb
        d = _rt.byte(s, i)
        if d < 128:
            _rt.str_put(r, at, d)
            at += 1
            i += 1
        else:
            m = uchar(s, i, n) & 7
            _rt.copy(r, at, s, i, m)
            at += m
            i += m
    _rt.copy(r, at, b, 0, lb)
    _rt.copy(r, at + lb, s, end, n - end)
    return _rt.str_done(r)


def tally(h: str, n: str, st: int, most: int) -> int:
    # pys_str_count(h, n, st, len(h)), up to most. One-byte needles use its optimized counting
    # loop in bounded chunks, so a small count does not search a long unchanged tail and a large
    # count keeps the same throughput. Multi-byte needles are counted by seek()'s
    # candidates; but -1 once the failed ones have cost more than the bytes passed (and 64), where
    # the count would go to memmem. replaced() then lists on: a text of costly candidates is
    # searched once, as before, not counted and searched again (DNA's "CA" in ACG took 1.6 times
    # as long, and "ab" * 70000 + "a" * 20000000 + "ab" 1.3 times)
    m = len(n)
    if m == 1:
        c = 0
        while st < len(h) and c < most:
            end = st + min(len(h) - st, max(65536, most - c))
            c += pys_str_count(h, n, st, end)
            st = end
        return min(c, most)
    first = _rt.byte(n, 0)
    last = len(h) - m
    c = 0
    i = st
    paid = st - 64
    while i <= last:
        k = scan(h, first, i, last + 1)
        if k < 0:
            break
        if match(h, k, n):
            c += 1
            if c == most:
                break
            i = k + m
        else:
            paid += toll(m)
            if paid > k:
                return -1
            i = k + 1
    return c


def replaced(s: str, a: str, b: str, count: int) -> str:
    # the first count occurrences of a replaced (all of them for a negative count), as CPython's
    # replace() makes them; an empty a as bytes.replace() puts it, between bytes
    n = len(s)
    if count == 0:
        return s
    if count < 0 or count > n:
        count = n + 1  # (more than a can occur)
    if len(a) == 0:
        # b before each of the first count - 1 bytes, and then once more (at the end, if count
        # reaches it)
        r = _rt.str_new(n + count * len(b))
        at = 0
        for i in range(count - 1):
            _rt.copy(r, at, b, 0, len(b))
            _rt.str_put(r, at + len(b), _rt.byte(s, i))
            at += len(b) + 1
        _rt.copy(r, at, b, 0, len(b))
        _rt.copy(r, at + len(b), s, count - 1, n - count + 1)
        return _rt.str_done(r)
    pos: list[int] = []  # where a occurs: one search pass, not one to count and one to copy
    dense = False
    j = 0
    cap = 65536  # occurrences listed before the list is weighed against the text it covers
    weigh = 16  # bytes per occurrence at most for replaced_dense(): 0 once tally() gives up
    while True:
        stop = count if count < cap else cap  # (the inner loop as before: its test the only one)
        while len(pos) < stop:
            j = again(s, a, j, n, 0, dense)
            if j == -1:
                break
            dense = j < -1
            if dense:
                j = -2 - j
            pos.append(j)
            j += len(a)
        if j == -1 or len(pos) == count:
            break
        if j <= cap * weigh:
            # A bounded count must stop counting at its limit, including for one-byte needles.
            rest = pys_str_count(s, a, j, n) if len(a) == 1 and count >= n else tally(s, a, j, count - len(pos))
            if rest >= 0:
                return replaced_dense(s, a, b, count, pos, rest)
            weigh = 0  # costly candidates (DNA's "CA" in ACG): searched once, listed
        cap *= 2  # sparse (long separators, lines): one pass, listed
    r = _rt.str_new(n + len(pos) * (len(b) - len(a)))
    i = 0
    at = 0
    for j in pos:
        _rt.copy(r, at, s, i, j - i)
        _rt.copy(r, at + j - i, b, 0, len(b))
        at += j - i + len(b)
        i = j + len(a)
    _rt.copy(r, at, s, i, n - i)
    return _rt.str_done(r)


def replaced_dense(s: str, a: str, b: str, count: int, pos: list[int], rest: int) -> str:
    # replaced() where its list pos of the first occurrences shows one every 16 bytes or more
    # often, so that a list of them all would outgrow the result ("*" * 10**7 replaced by "" took
    # 7.6 times runtime.c's memory), and rest more were counted after them: the result allocated
    # at its final size and each further occurrence copied into it as it is found, as runtime.c's
    # replace did. An empty gap or replacement costs no copy, and one byte of replacement a store.
    # The search is scan() and match(), not again(), whose seek() LLVM inlines into replaced()
    # only while that is its one caller: tally() found the failed candidates no costlier than
    # the bytes they passed, so these are the same candidates at the same cost
    n = len(s)
    m = len(a)
    lb = len(b)
    c = _rt.byte(b, 0) if lb == 1 else 0
    first = _rt.byte(a, 0)
    if rest > count - len(pos):
        rest = count - len(pos)
    r = _rt.str_new(n + (len(pos) + rest) * (lb - m))
    i = 0
    at = 0
    for t in range(len(pos) + rest):
        if t < len(pos):
            j = pos[t]
        else:
            j = scan(s, first, i, n - m + 1)
            while not match(s, j, a):
                j = scan(s, first, j + 1, n - m + 1)
        if j > i:
            _rt.copy(r, at, s, i, j - i)
            at += j - i
        if lb == 1:
            _rt.str_put(r, at, c)
        elif lb > 1:
            _rt.copy(r, at, b, 0, lb)
        at += lb
        i = j + m
    _rt.copy(r, at, s, i, n - i)
    return _rt.str_done(r)


def ws(c: int) -> bool:
    # an ASCII whitespace byte
    return c == 32 or (c >= 9 and c <= 13) or (c >= 28 and c <= 31)


def uchar(s: str, i: int, n: int) -> int:
    # the character at byte i of s[:n] (i < n), as runtime.c's u8char reads it: a UTF-8 sequence
    # as chr() writes it (no overlong form, nothing above U+10FFFF), else the one byte. Its code
    # point * 8 + its byte count
    c = _rt.byte(s, i)
    k = 1 if c > 244 else 4 if c >= 240 else 3 if c >= 224 else 2 if c >= 194 else 1
    if k == 1 or k > _rt.wrap_sub(n, i):
        return c * 8 + 1
    v = c & _rt.lshr(127, k)
    for j in range(1, k):
        b = _rt.byte(s, _rt.wrap_add(i, j))
        if b & 192 != 128:
            return c * 8 + 1
        v = _rt.shl(v, 6) | (b & 63)  # (below 2**21)
    if v < (128 if k == 2 else 2048 if k == 3 else 65536) or v > 1114111:
        return c * 8 + 1
    return _rt.shl(v, 3) | k


def utwo(s: str, i: int, c: int) -> int:
    # the two-byte character (U+0080 to U+07FF) of s that begins with the byte c at i, as uchar
    # reads it, else -1. utwo and uthree read most text that is not ASCII. Each calls nothing
    # and reads only bytes that it has compared with the length, which leaves no check that
    # could fail: they are small enough to become part of each loop that reads characters. Such
    # a loop steps by the count of the reader that succeeded, not by a count taken from the
    # bytes, so that the processor can begin the next character before this one is read
    if c > 193 and c < 224 and i >= 0 and _rt.wrap_add(i, 1) < len(s):
        b = _rt.byte(s, _rt.wrap_add(i, 1))
        if b & 192 == 128:
            return _rt.shl(c & 31, 6) | (b & 63)
    return -1


def uthree(s: str, i: int, c: int) -> int:
    # (utwo's, for the three-byte character, U+0800 to U+FFFF)
    if c > 223 and c < 240 and i >= 0 and _rt.wrap_add(i, 2) < len(s):
        b = _rt.byte(s, _rt.wrap_add(i, 1))
        d = _rt.byte(s, _rt.wrap_add(i, 2))
        if b & 192 == 128 and d & 192 == 128:
            v = _rt.shl(c & 15, 12) | _rt.shl(b & 63, 6) | (d & 63)
            if v > 2047:
                return v
    return -1


def pys_ascii(s: str) -> str:
    # ascii() receives repr's bytes: escape only its non-ASCII characters, with uchar's
    # one-byte fallback and surrogate handling. Count once, then fill one exact-size str.
    n = len(s)
    size = n
    first = n
    i = 0
    while i < n:
        if _rt.byte(s, i) < 128:
            i = _rt.wrap_add(i, 1)
            continue
        if first == n:
            first = i
        u = uchar(s, i, n)
        cp = _rt.lshr(u, 3)
        extra = (4 if cp < 256 else 6 if cp < 65536 else 10) - (u & 7)
        if size > _rt.wrap_sub(9223372036854775807, extra):
            raise MemoryError
        size = _rt.wrap_add(size, extra)
        i = _rt.wrap_add(i, u & 7)
    r = _rt.str_new(size)  # also checks the header and trailing NUL fit
    _rt.copy(r, 0, s, 0, first)  # the whole input when it is ASCII, still a fresh result
    at = first
    i = first
    while i < n:
        u = uchar(s, i, n)
        cp = _rt.lshr(u, 3)
        digits = 2 if cp < 256 else 4 if cp < 65536 else 8
        _rt.str_put(r, at, 92)
        _rt.str_put(r, _rt.wrap_add(at, 1), 120 if digits == 2 else 117 if digits == 4 else 85)
        for j in range(digits):
            d = _rt.lshr(cp, 4 * (digits - 1 - j)) & 15
            _rt.str_put(r, _rt.wrap_add(at, j + 2), (48 if d < 10 else 87) + d)
        at = _rt.wrap_add(at, digits + 2)
        i = _rt.wrap_add(i, u & 7)
        start = i
        while i < n and _rt.byte(s, i) < 128:
            i = _rt.wrap_add(i, 1)
        if i > start:
            count = _rt.wrap_sub(i, start)
            _rt.copy(r, at, s, start, count)
            at = _rt.wrap_add(at, count)
    return _rt.str_done(r)


def uspace(cp: int) -> bool:
    # str.isspace() of code point cp (Unicode 15.1, CPython 3.13): ASCII's and these
    if cp < 128:
        return ws(cp)
    return cp == 133 or cp == 160 or cp == 5760 or (cp >= 8192 and cp <= 8202) or cp == 8232 or cp == 8233 or cp == 8239 or cp == 8287 or cp == 12288


def wsat(s: str, i: int, n: int) -> int:
    # the character at byte i of s[:n] is whitespace: its byte count, else minus that (an ASCII
    # byte is tested inline; only a non-ASCII one is decoded)
    c = _rt.byte(s, i)
    if c < 128:
        return 1 if ws(c) else -1
    u = uchar(s, i, n)
    return u & 7 if uspace(_rt.lshr(u, 3)) else -(u & 7)


def back(s: str, j: int) -> int:
    # the byte count of the character that ends at byte j (j > 0): a UTF-8 sequence that ends
    # there, as uchar reads it, else one byte (runtime.c's uback)
    if _rt.byte(s, _rt.wrap_sub(j, 1)) < 128:
        return 1
    i = _rt.wrap_sub(j, 1)
    while i > 0 and _rt.wrap_sub(j, i) < 4 and _rt.byte(s, i) & 192 == 128:
        i = _rt.wrap_sub(i, 1)
    return _rt.wrap_sub(j, i) if uchar(s, i, j) & 7 == _rt.wrap_sub(j, i) else 1


def wsback(s: str, j: int) -> int:
    # as wsat, for the character that ends at byte j (j > 0)
    c = _rt.byte(s, _rt.wrap_sub(j, 1))
    if c < 128:
        return 1 if ws(c) else -1
    b = back(s, j)
    return wsat(s, _rt.wrap_sub(j, b), j)


def stripped(s: str, i: int, n: int, cs: str) -> int:
    # as wsat, for the characters of cs (whitespace if cs was omitted: null), so that a
    # character of several bytes is stripped whole or not at all, as CPython strips code points
    if _rt.null(cs):
        return wsat(s, i, n)
    c = _rt.byte(s, i)
    if c < 128:
        return 1 if _rt.find_byte(cs, c, 0, len(cs)) >= 0 else -1
    k = uchar(s, i, n) & 7
    j = 0
    while j < len(cs):
        m = uchar(cs, j, len(cs)) & 7
        if m == k and _rt.same(cs, j, s, i, m):
            return k
        j = _rt.wrap_add(j, m)
    return -k


def strip_byte(c: int, cs: str) -> bool:
    # whether strip() strips the ASCII byte c: whitespace if cs was omitted (null), else a byte of cs
    return ws(c) if _rt.null(cs) else _rt.find_byte(cs, c, 0, len(cs)) >= 0


def strip(s: str, cs: str, m: int) -> str:
    # m: 1 left, 2 right, 3 both; character by character (an ASCII byte tested here, see scan_ws)
    i = 0
    j = len(s)
    if m & 1:
        while i < j:
            c = _rt.byte(s, i)
            k = (1 if strip_byte(c, cs) else -1) if c < 128 else stripped(s, i, j, cs)
            if k < 0:
                break
            i = _rt.wrap_add(i, k)
    if m & 2:
        while j > i:
            c = _rt.byte(s, _rt.wrap_sub(j, 1))
            if c < 128:
                if not strip_byte(c, cs):
                    break
                j = _rt.wrap_sub(j, 1)
            else:
                b = back(s, j)
                if stripped(s, _rt.wrap_sub(j, b), j, cs) < 0:
                    break
                j = _rt.wrap_sub(j, b)
    return s[i:j]


def pys_str_strip(s: str, cs: str) -> str:
    return strip(s, cs, 3)


def pys_str_lstrip(s: str, cs: str) -> str:
    return strip(s, cs, 1)


def pys_str_rstrip(s: str, cs: str) -> str:
    return strip(s, cs, 2)


def digit(c: int) -> bool:
    return c >= 48 and c <= 57


def lowc(c: int) -> bool:
    return c >= 97 and c <= 122


def upc(c: int) -> bool:
    return c >= 65 and c <= 90


def pys_unicode_flags(cp: int) -> int: ...


def every(s: str, mask: int) -> int:
    # Every code point has a requested Unicode property, and there is at least one.
    # ASCII stays a byte scan; runtime.c's pys_unicode_flags supplies alpha=1, digit=2,
    # decimal=4, numeric=8.
    n = len(s)
    if n == 0:
        return 0
    i = 0
    while i < n:
        c = _rt.byte(s, i)
        if c < 128:
            if not ((mask & 14 != 0 and digit(c)) or (mask & 1 != 0 and lowc(c | 32))):
                return 0
            i = _rt.wrap_add(i, 1)
        else:
            k = 2
            cp = utwo(s, i, c)
            if cp < 0:
                k = 3
                cp = uthree(s, i, c)
                if cp < 0:
                    ch = uchar(s, i, n)
                    k = ch & 7
                    cp = _rt.lshr(ch, 3)
            if pys_unicode_flags(cp) & mask == 0:
                return 0
            i = _rt.wrap_add(i, k)
    return 1


def pys_unicode_case_flags(cp: int) -> int: ...


def pys_unicode_case_map(cp: int, kind: int) -> int: ...


def pys_unicode_case_ignorable(cp: int) -> int: ...


def uprev(s: str, i: int, n: int) -> int:
    # the character of s[:n] that ends before byte i (0 < i <= n), as uchar reads it going
    # forward: the sequence that the nearest byte before i that continues none begins, if it
    # ends at i; else the one byte before i, which begins no character
    j = _rt.wrap_sub(i, 1)
    while j > 0 and _rt.wrap_sub(i, j) < 4 and _rt.byte(s, j) & 192 == 128:
        j = _rt.wrap_sub(j, 1)
    u = uchar(s, j, n)
    if u & 7 == _rt.wrap_sub(i, j):
        return u
    return _rt.byte(s, _rt.wrap_sub(i, 1)) * 8 + 1


def ucontext(u: int) -> int:
    # the character uchar read as u in the context of a capital sigma: 1 where it is cased, 2
    # where it is case-ignorable (runtime.c's pys_unicode_case_ignorable). A byte that begins
    # no character is neither
    if u & 7 == 1 and u > 1023:
        return 0
    c = _rt.lshr(u, 3)
    return (1 if pys_unicode_case_flags(c) != 0 else 0) | (2 if pys_unicode_case_ignorable(c) != 0 else 0)


def final_sigma(s: str, i: int, n: int) -> bool:
    # whether the capital sigma at byte i of s[:n] lowers to the final form, as CPython's
    # handle_capital_sigma decides: a cased letter comes before it and none after it,
    # case-ignorable characters aside
    j = i
    before = False
    while j > 0:
        u = uprev(s, j, n)
        f = ucontext(u)
        if f & 2 == 0:
            before = f & 1 != 0
            break
        j = _rt.wrap_sub(j, u & 7)
    if not before:
        return False
    j = _rt.wrap_add(i, 2)
    while j < n:
        u = uchar(s, j, n)
        f = ucontext(u)
        if f & 2 == 0:
            return f & 1 == 0
        j = _rt.wrap_add(j, u & 7)
    return True


def uput(r: str, at: int, c: int, k: int) -> None:
    # code point c's k UTF-8 bytes (k > 1) into r from byte at
    if k == 2:
        _rt.str_put(r, at, 192 | _rt.lshr(c, 6))
    else:
        if k == 3:
            _rt.str_put(r, at, 224 | _rt.lshr(c, 12))
        else:
            _rt.str_put(r, at, 240 | _rt.lshr(c, 18))
            _rt.str_put(r, _rt.wrap_add(at, k - 3), 128 | (_rt.lshr(c, 12) & 63))
        _rt.str_put(r, _rt.wrap_add(at, k - 2), 128 | (_rt.lshr(c, 6) & 63))
    _rt.str_put(r, _rt.wrap_add(at, k - 1), 128 | (c & 63))


def mapu(s: str, how: int, r: str, room: int) -> int:
    # str's case methods as CPython maps each character (do_lower, do_upper, do_swapcase,
    # do_capitalize, do_title, do_casefold: how 0 to 5), for a str with bytes that are not
    # ASCII: the number of bytes of the result. It writes them into r while they fit its room
    # bytes, and gives -1 once they do not; with no room (-1) it only counts them. A character
    # that is not ASCII maps to one to three code points of 21 bits, the first lowest
    # (runtime.c's pys_unicode_case_map: kind 0 lower, 1 upper, 2 title, 3 casefold): each
    # character takes one mapping, which how chooses, and a capital sigma (U+03A3) lowers by
    # its context (CPython's lower_ucs4). A byte that begins no character is kept, and is no
    # letter
    n = len(s)
    i = 0
    at = 0
    prev = False  # (title: the character before is cased)
    fixed = 1 if how == 1 else 3 if how == 5 else 0  # (lower, upper and casefold: one mapping)
    while i < n:
        c = _rt.byte(s, i)
        k = 1
        cp = -1  # (the character where it is not ASCII)
        if c > 193:
            k = 2
            cp = utwo(s, i, c)
            if cp < 0:
                k = 3
                cp = uthree(s, i, c)
                if cp < 0:
                    u = uchar(s, i, n)
                    k = u & 7
                    if k > 1:
                        cp = _rt.lshr(u, 3)
        if cp < 0:
            # one byte: an ASCII character, mapped here, or a byte that begins no character
            if c > 127:
                prev = False
            elif how == 1:
                c = c & 223 if lowc(c) else c
            elif how == 0 or how == 5:
                c = c | 32 if upc(c) else c
            elif how == 2:
                c = c ^ 32 if lowc(c | 32) else c
            elif how == 3:
                c = (c & 223 if lowc(c) else c) if i == 0 else (c | 32 if upc(c) else c)
            else:
                letter = lowc(c | 32)
                c = (c | 32 if upc(c) else c) if prev else (c & 223 if lowc(c) else c)
                prev = letter
            if room >= 0:
                if at >= room:
                    return -1
                _rt.str_put(r, at, c)
            at = _rt.wrap_add(at, 1)
            i = _rt.wrap_add(i, 1)
            continue
        kind = fixed
        if how == 2:
            f = pys_unicode_case_flags(cp)
            kind = 0 if f & 1 != 0 else 1 if f & 2 != 0 else -1
        elif how == 3:
            kind = 2 if i == 0 else 0
        elif how == 4:
            kind = 0 if prev else 2
            prev = pys_unicode_case_flags(cp) != 0
        m = cp
        if kind == 0 and cp == 931:
            m = 962 if final_sigma(s, i, n) else 963
        elif kind >= 0:
            m = pys_unicode_case_map(cp, kind)
        if m == cp:
            # unchanged, as most characters of most text are: its bytes as they are
            if room >= 0:
                if _rt.wrap_add(at, k) > room:
                    return -1
                for j in range(k):
                    _rt.str_put(r, _rt.wrap_add(at, j), _rt.byte(s, _rt.wrap_add(i, j)))
            at = _rt.wrap_add(at, k)
        elif k == 2 and m > 127 and m < 2048:
            # (a two-byte character to another, as most that change do)
            if room >= 0:
                if _rt.wrap_add(at, 2) > room:
                    return -1
                _rt.str_put(r, at, 192 | _rt.lshr(m, 6))
                _rt.str_put(r, _rt.wrap_add(at, 1), 128 | (m & 63))
            at = _rt.wrap_add(at, 2)
        else:
            while True:
                c = m & 2097151
                w = 1 if c < 128 else 2 if c < 2048 else 3 if c < 65536 else 4
                if room >= 0:
                    if _rt.wrap_add(at, w) > room:
                        return -1
                    if w == 1:
                        _rt.str_put(r, at, c)
                    else:
                        uput(r, at, c, w)
                at = _rt.wrap_add(at, w)
                m = _rt.lshr(m, 21)
                if m == 0:
                    break
        i = _rt.wrap_add(i, k)
    return at


def upatch(s: str, how: int, r: str) -> bool:
    # The characters of s that are not ASCII, mapped in r, which holds s with its ASCII
    # characters mapped as how tells (0 lower, 1 upper, 2 swapcase, 3 capitalize, 5 casefold:
    # none of them maps an ASCII character by what is around it). A character that does not
    # change needs nothing, and most others map to as many bytes, which take its place.
    # False where a mapping has another count of bytes: r is then to be mapped anew (ucasemap)
    n = len(s)
    fixed = 1 if how == 1 else 3 if how == 5 else 0  # (lower, upper and casefold: one mapping)
    i = 0
    while i < n:
        c = _rt.byte(s, i)
        if c < 128:
            i = _rt.wrap_add(i, 1)
            continue
        k = 2
        cp = utwo(s, i, c)
        if cp < 0:
            k = 3
            cp = uthree(s, i, c)
            if cp < 0:
                u = uchar(s, i, n)
                k = u & 7
                if k == 1:
                    i = _rt.wrap_add(i, 1)
                    continue
                cp = _rt.lshr(u, 3)
        kind = fixed
        if how == 2:
            f = pys_unicode_case_flags(cp)
            kind = 0 if f & 1 != 0 else 1 if f & 2 != 0 else -1
        elif how == 3:
            kind = 2 if i == 0 else 0
        m = cp
        if kind == 0 and cp == 931:
            m = 962 if final_sigma(s, i, n) else 963
        elif kind >= 0:
            m = pys_unicode_case_map(cp, kind)
        if m != cp:
            if k == 2 and m > 127 and m < 2048:
                _rt.str_put(r, i, 192 | _rt.lshr(m, 6))
                _rt.str_put(r, _rt.wrap_add(i, 1), 128 | (m & 63))
            else:
                w = 0
                t = m
                while t != 0:
                    c = t & 2097151
                    w = _rt.wrap_add(w, 1 if c < 128 else 2 if c < 2048 else 3 if c < 65536 else 4)
                    t = _rt.lshr(t, 21)
                if w != k:
                    return False
                at = i
                while m != 0:
                    c = m & 2097151
                    w = 1 if c < 128 else 2 if c < 2048 else 3 if c < 65536 else 4
                    if w == 1:
                        _rt.str_put(r, at, c)
                    else:
                        uput(r, at, c, w)
                    at = _rt.wrap_add(at, w)
                    m = _rt.lshr(m, 21)
        i = _rt.wrap_add(i, k)
    return True


def umapped(s: str, how: int, r: str) -> str:
    # the result of a case method (upatch's how) for a str s with bytes that are not ASCII,
    # given r as that method's ASCII loop filled it
    if upatch(s, how, r):
        return _rt.str_done(r)
    return ucasemap(s, how, r)


def ucasemap(s: str, how: int, r: str) -> str:
    # mapu's result, given a new str r of s's size. Most mappings keep a character's size in
    # bytes, so r is filled first: it is the result where that fits exactly, and is copied where
    # the result is shorter. A longer result is counted, then filled. No character maps to more
    # than three times its bytes (tools/unicode_classification_tables.py checks each), so a str
    # whose result's size could not be counted is refused as an allocation of that size is
    # (MemoryError)
    n = len(s)
    size = mapu(s, how, r, n)
    if size == n:
        return _rt.str_done(r)
    if size < 0:
        if n > 3074457345618258602:
            _rt.str_new(-1)
        size = mapu(s, how, s, -1)
        r = _rt.str_new(size)
        mapu(s, how, r, size)
        return _rt.str_done(r)
    t = _rt.str_new(size)
    _rt.copy(t, 0, r, 0, size)
    return _rt.str_done(t)


def ucased(s: str, up: bool) -> int:
    # isupper / islower of a str with bytes that are not ASCII, as CPython tests each
    # character: none of the other case or titlecase, and one of this case
    n = len(s)
    seen = 0
    i = 0
    while i < n:
        c = _rt.byte(s, i)
        f = 0  # (upper 1, lower 2, titlecase 4: ASCII by its letters' ranges, the rest from runtime.c)
        k = 1
        if c < 128:
            if lowc(c | 32):
                f = 2 if c & 32 != 0 else 1
        else:
            k = 2
            cp = utwo(s, i, c)
            if cp < 0:
                k = 3
                cp = uthree(s, i, c)
                if cp < 0:
                    u = uchar(s, i, n)
                    k = u & 7
                    cp = _rt.lshr(u, 3)
            if k > 1:
                f = pys_unicode_case_flags(cp)
        if f & (6 if up else 5) != 0:
            return 0
        if f != 0:
            seen = 1
        i = _rt.wrap_add(i, k)
    return seen


def utitled(s: str) -> int:
    # istitle of a str with bytes that are not ASCII, as CPython's: an uppercase or titlecase
    # character only after an uncased one, a lowercase one only after a cased one, and one of
    # them
    n = len(s)
    prev = False
    seen = 0
    i = 0
    while i < n:
        c = _rt.byte(s, i)
        f = 0  # (ucased's)
        k = 1
        if c < 128:
            if lowc(c | 32):
                f = 2 if c & 32 != 0 else 1
        else:
            k = 2
            cp = utwo(s, i, c)
            if cp < 0:
                k = 3
                cp = uthree(s, i, c)
                if cp < 0:
                    u = uchar(s, i, n)
                    k = u & 7
                    cp = _rt.lshr(u, 3)
            if k > 1:
                f = pys_unicode_case_flags(cp)
        if f & 5 != 0:
            if prev:
                return 0
            prev = True
            seen = 1
        elif f != 0:
            if not prev:
                return 0
            prev = True
            seen = 1
        else:
            prev = False
        i = _rt.wrap_add(i, k)
    return seen


def nonascii(s: str) -> bool:
    # whether a byte of s is not ASCII (one reduction, which LLVM vectorizes)
    hi = False
    for i in range(len(s)):
        hi |= _rt.byte(s, i) > 127
    return hi


def cased(s: str, up: bool) -> int:
    # isupper / islower of ASCII letters; -1 for a letter of the other case, which decides
    # for any str, and 2 more where a byte is not ASCII. A str of fewer than 16 bytes, as most
    # are, gathers its bytes' union in the loop; a long one keeps the loop to its tests and is
    # scanned for such a byte only where it comes to an end (nonascii)
    seen = 0
    n = len(s)
    if n < 16:
        acc = 0
        for i in range(n):
            c = _rt.byte(s, i)
            acc |= c
            if lowc(c):
                if up:
                    return -1
                seen = 1
            if upc(c):
                if not up:
                    return -1
                seen = 1
        return seen | 2 if acc > 127 else seen
    for i in range(n):
        c = _rt.byte(s, i)
        if lowc(c):
            if up:
                return -1
            seen = 1
        if upc(c):
            if not up:
                return -1
            seen = 1
    return seen | 2 if nonascii(s) else seen


def pys_str_isdigit(s: str) -> int:
    return every(s, 2)


def pys_str_isalpha(s: str) -> int:
    return every(s, 1)


def pys_str_isalnum(s: str) -> int:
    return every(s, 15)


def pys_str_isspace(s: str) -> int:
    # all characters are whitespace (Unicode's, character by character), and there is one
    return 1 if len(s) > 0 and scan_ws(s, 0, len(s), False) == len(s) else 0


def pys_str_isupper(s: str) -> int:
    # ASCII letters decide where one is of the other case, or every byte is ASCII; else the
    # str's characters do, as CPython tests them (ucased): at once for a str that begins with
    # one that is not ASCII, as text in most scripts does
    if len(s) > 0 and _rt.byte(s, 0) > 127:
        return ucased(s, True)
    r = cased(s, True)
    if r < 0:
        return 0
    return ucased(s, True) if r > 1 else r


def pys_str_islower(s: str) -> int:
    if len(s) > 0 and _rt.byte(s, 0) > 127:
        return ucased(s, False)
    r = cased(s, False)
    if r < 0:
        return 0
    return ucased(s, False) if r > 1 else r


def pys_str_isdecimal(s: str) -> int:
    return every(s, 4)


def pys_str_isnumeric(s: str) -> int:
    return every(s, 8)


def pys_str_isascii(s: str) -> int:
    for i in range(len(s)):
        if _rt.byte(s, i) > 127:
            return 0
    return 1


def tolow(c: int) -> int:
    # The byte c, an ASCII upper-case letter lowered, with no test: bit 7 of c + 63 is set from
    # 'A' on and that of c + 37 from '[' on, so the first without the second marks the letters,
    # once the bytes above 127 are left out (c ^ 128); the letter's case is bit 5, two places
    # below. Every operation keeps to the byte's eight bits, which lets LLVM map sixteen bytes
    # in as many instructions, where a range test of the 64-bit value takes six times as many
    return c | _rt.lshr(_rt.wrap_add(c, 63) & (_rt.wrap_add(c, 37) ^ 128) & (c ^ 128) & 128, 2)


def toup(c: int) -> int:
    # (tolow's, for 'a' to 'z': an ASCII lower-case letter raised)
    return c ^ _rt.lshr(_rt.wrap_add(c, 31) & (_rt.wrap_add(c, 5) ^ 128) & (c ^ 128) & 128, 2)


def toswap(c: int) -> int:
    # (an ASCII letter of either case, which c | 32 makes a lower-case one: its case changed)
    d = c | 32
    return c ^ _rt.lshr(_rt.wrap_add(d, 31) & (_rt.wrap_add(d, 5) ^ 128) & (c ^ 128) & 128, 2)


def mapcase(s: str, how: int) -> str:
    # 0 lower, 1 upper, 2 swap: ASCII letters only (one loop per case, which LLVM vectorizes)
    n = len(s)
    r = _rt.str_new(n)
    if how == 0:
        for i in range(n):
            _rt.str_put(r, i, tolow(_rt.byte(s, i)))
    elif how == 1:
        for i in range(n):
            _rt.str_put(r, i, toup(_rt.byte(s, i)))
    else:
        for i in range(n):
            _rt.str_put(r, i, toswap(_rt.byte(s, i)))
    return _rt.str_done(r)


def mapstr(s: str, how: int, text: int) -> str:
    # mapcase for a long str: its loops, which also tell whether a byte is not ASCII. Such a str has
    # characters that CPython maps by their Unicode case, or bytes that begin none: umapped
    # (text: its how) maps those. LLVM still vectorizes each loop: it reads the length after the
    # allocation, as its index checks do, which leaves one bound, and |= of a bool is one
    # reduction of the bytes' width (or would branch)
    r = _rt.str_new(len(s))
    hi = False
    if how == 0:
        for i in range(len(s)):
            c = _rt.byte(s, i)
            hi |= c > 127
            _rt.str_put(r, i, tolow(c))
    elif how == 1:
        for i in range(len(s)):
            c = _rt.byte(s, i)
            hi |= c > 127
            _rt.str_put(r, i, toup(c))
    else:
        for i in range(len(s)):
            c = _rt.byte(s, i)
            hi |= c > 127
            _rt.str_put(r, i, toswap(c))
    if hi:
        return umapped(s, text, r)
    return _rt.str_done(r)


def pys_str_upper(s: str) -> str:
    # A str of fewer than 16 bytes, as most are, is mapped here: a test of each byte, which
    # costs such a str less than the call and the operations that mapstr's loops are
    # vectorized for. The bytes' union tells whether one is not ASCII (umapped then)
    n = len(s)
    if n > 15:
        return mapstr(s, 1, 1)
    r = _rt.str_new(n)
    acc = 0
    for i in range(n):
        c = _rt.byte(s, i)
        acc |= c
        _rt.str_put(r, i, c & 223 if lowc(c) else c)
    return umapped(s, 1, r) if acc > 127 else _rt.str_done(r)


def pys_str_lower(s: str) -> str:
    n = len(s)
    if n > 15:
        return mapstr(s, 0, 0)
    r = _rt.str_new(n)
    acc = 0
    for i in range(n):
        c = _rt.byte(s, i)
        acc |= c
        _rt.str_put(r, i, c | 32 if upc(c) else c)
    return umapped(s, 0, r) if acc > 127 else _rt.str_done(r)


def pys_str_casefold(s: str) -> str:
    n = len(s)
    if n > 15:
        return mapstr(s, 0, 5)
    r = _rt.str_new(n)
    acc = 0
    for i in range(n):
        c = _rt.byte(s, i)
        acc |= c
        _rt.str_put(r, i, c | 32 if upc(c) else c)
    return umapped(s, 5, r) if acc > 127 else _rt.str_done(r)


def pys_str_swapcase(s: str) -> str:
    n = len(s)
    if n > 15:
        return mapstr(s, 2, 2)
    r = _rt.str_new(n)
    acc = 0
    for i in range(n):
        c = _rt.byte(s, i)
        acc |= c
        _rt.str_put(r, i, c ^ 32 if lowc(c | 32) else c)
    return umapped(s, 2, r) if acc > 127 else _rt.str_done(r)


def pys_str_capitalize(s: str) -> str:
    # ASCII letters, the first raised and the others lowered; a str with any other byte by its
    # characters (umapped). A short str by a test of each byte, as pys_str_upper's; a long one
    # lowered as mapstr's loop does, then its first byte raised
    n = len(s)
    r = _rt.str_new(len(s))
    if n < 16:
        acc = 0
        for i in range(n):
            c = _rt.byte(s, i)
            acc |= c
            if (i == 0 and lowc(c)) or (i > 0 and upc(c)):
                c ^= 32
            _rt.str_put(r, i, c)
        return umapped(s, 3, r) if acc > 127 else _rt.str_done(r)
    hi = False
    for i in range(len(s)):
        c = _rt.byte(s, i)
        hi |= c > 127
        _rt.str_put(r, i, tolow(c))
    _rt.str_put(r, 0, toup(_rt.byte(s, 0)))
    if hi:
        return umapped(s, 3, r)
    return _rt.str_done(r)


def pys_str_title(s: str) -> str:
    # a letter after a letter is lowered, any other raised: ASCII letters, unless a byte is not
    # ASCII, when CPython's characters tell (ucasemap): at once for a str that begins with such
    # a byte, as text in most scripts does
    n = len(s)
    r = _rt.str_new(len(s))
    if n > 0 and _rt.byte(s, 0) > 127:
        return ucasemap(s, 4, r)
    prev = False
    if n < 16:
        # (a short str, as most are: its bytes' union, gathered in the loop)
        acc = 0
        for i in range(n):
            c = _rt.byte(s, i)
            acc |= c
            if (prev and upc(c)) or (not prev and lowc(c)):
                _rt.str_put(r, i, c ^ 32)
            else:
                _rt.str_put(r, i, c)
            prev = lowc(c) or upc(c)
        return ucasemap(s, 4, r) if acc > 127 else _rt.str_done(r)
    if nonascii(s):
        return ucasemap(s, 4, r)
    for i in range(len(s)):
        c = _rt.byte(s, i)
        if (prev and upc(c)) or (not prev and lowc(c)):
            _rt.str_put(r, i, c ^ 32)
        else:
            _rt.str_put(r, i, c)
        prev = lowc(c) or upc(c)
    return _rt.str_done(r)


def pys_str_istitle(s: str) -> int:
    # CPython's istitle, over ASCII letters. A byte that is not ASCII may be of a cased
    # character, which the letters after it follow: the str's characters tell then (utitled)
    prev = False
    seen = 0
    hi = False
    for i in range(len(s)):
        c = _rt.byte(s, i)
        if upc(c):
            if prev:
                return utitled(s) if hi else 0
            prev = True
            seen = 1
        elif lowc(c):
            if not prev:
                return utitled(s) if hi else 0
            prev = True
            seen = 1
        else:
            prev = False
            if c > 127:
                hi = True
    return utitled(s) if hi else seen


def ulen(s: str) -> int:
    # the length in characters: runtime.c's count, which len() gives (u8char's characters, as
    # uchar reads them, counted once and kept in the str)
    return pys_text_len(s)


def fillrun(r: str, at: int, fill: str, count: int) -> None:
    # count copies of fill into r from byte at: one copy, then copies of what is there, doubling
    total = count * len(fill)
    if total <= 0:
        return
    _rt.copy(r, at, fill, 0, len(fill))
    done = len(fill)
    while done < total:
        k = done if done <= total - done else total - done
        _rt.copy(r, at + done, r, at, k)
        done += k


def pad(s: str, w: int, fill: str, how: int) -> str:
    # how: 0 right, 1 left, 2 center; widths count characters; fill is null for a space
    if not _rt.null(fill) and ulen(fill) != 1:
        raise TypeError("The fill character must be exactly one character long")
    f = " " if _rt.null(fill) else fill
    n = ulen(s)
    if n >= w:
        return s
    gap = w - n
    left = 0 if how == 1 else gap if how == 0 else gap // 2 + (gap & w & 1)  # CPython's centering
    if len(f) == 1:
        # one byte: stores that LLVM turns into memset, and calls small enough to inline
        if gap > 9223372036854775807 - len(s):
            raise MemoryError
        c = _rt.byte(f, 0)
        r = _rt.str_new(len(s) + gap)
        for i in range(left):
            _rt.str_put(r, i, c)
        _rt.copy(r, left, s, 0, len(s))
        for i in range(left + len(s), len(s) + gap):
            _rt.str_put(r, i, c)
        return _rt.str_done(r)
    if gap > (9223372036854775807 - len(s)) // len(f):
        raise MemoryError
    r = _rt.str_new(len(s) + gap * len(f))
    fillrun(r, 0, f, left)
    _rt.copy(r, left * len(f), s, 0, len(s))
    fillrun(r, left * len(f) + len(s), f, gap - left)
    return _rt.str_done(r)


def pys_str_ljust(s: str, w: int, fill: str) -> str:
    return pad(s, w, fill, 1)


def pys_str_rjust(s: str, w: int, fill: str) -> str:
    return pad(s, w, fill, 0)


def pys_str_center(s: str, w: int, fill: str) -> str:
    return pad(s, w, fill, 2)


def pys_str_zfill(s: str, w: int) -> str:
    n = ulen(s)
    if n >= w:
        return s
    z = w - n
    if z > 9223372036854775807 - len(s):
        raise MemoryError
    r = _rt.str_new(len(s) + z)
    fillrun(r, 0, "0", z)
    _rt.copy(r, z, s, 0, len(s))
    if len(s) > 0 and (_rt.byte(s, 0) == 43 or _rt.byte(s, 0) == 45):
        # a sign moves in front of the zeros
        _rt.str_put(r, 0, _rt.byte(s, 0))
        _rt.str_put(r, z, 48)
    return _rt.str_done(r)


def pys_str_partition(s: str, sep: str) -> tuple[str, str, str]:
    if len(sep) == 0:
        raise ValueError("empty separator")
    i = search(s, sep, 0, len(s)) if len(sep) <= len(s) else -1
    if i < 0:
        return (s, "", "")
    return (s[:i], sep, s[i + len(sep) :])


def pys_str_rpartition(s: str, sep: str) -> tuple[str, str, str]:
    if len(sep) == 0:
        raise ValueError("empty separator")
    i = rsearch(s, sep, 0, len(s))
    if i < 0:
        return ("", "", s)
    return (s[:i], sep, s[i + len(sep) :])


def pys_str_removeprefix(s: str, p: str) -> str:
    if len(p) > 0 and len(s) >= len(p) and _rt.same(s, 0, p, 0, len(p)):
        return s[len(p) :]
    return s


def pys_str_removesuffix(s: str, p: str) -> str:
    if len(p) > 0 and len(s) >= len(p) and _rt.same(s, len(s) - len(p), p, 0, len(p)):
        return s[: len(s) - len(p)]
    return s


def pys_str_expandtabs(s: str, size: int) -> str:
    if size > 2147483647 or size < -2147483648:
        raise OverflowError("Python int too large to convert to C int")  # CPython's C int
    # two passes: the length, then the bytes
    r = _rt.str_new(0)
    for k in range(2):
        col = 0
        at = 0
        more = 0  # the bytes left of a character of several, as uchar reads it (one column)
        for i in range(len(s)):
            c = _rt.byte(s, i)
            if c == 9:
                if size > 0:
                    sp = size - col % size
                    col += sp
                    for _ in range(sp if k == 1 else 0):
                        _rt.str_put(r, at, 32)
                        at += 1
                    at += sp if k == 0 else 0
            else:
                if k == 1:
                    _rt.str_put(r, at, c)
                at += 1
                if c == 10 or c == 13:
                    col = 0
                elif more > 0:
                    more -= 1
                else:
                    col += 1
                    if c > 127:
                        more = (uchar(s, i, len(s)) & 7) - 1
        if k == 0:
            r = _rt.str_new(at)
    return _rt.str_done(r)


def pys_str_join(sep: str, l: list[str]) -> str:
    # iterating (no index checks), and a separator of one byte stored as a byte
    m = len(sep)
    n = 0
    i = 0
    for x in l:
        if _rt.null(x):
            # an item of a list[str | None]
            raise TypeError("sequence item " + str(i) + ": expected str instance, NoneType found")
        n += len(x)
        i += 1
    if len(l) > 1:
        n += m * (len(l) - 1)
    r = _rt.str_new(n)
    at = 0
    c = _rt.byte(sep, 0) if m == 1 else -1
    first = True
    for x in l:
        if not first and m > 0:
            if c >= 0:
                _rt.str_put(r, at, c)
            else:
                _rt.copy(r, at, sep, 0, m)
            at += m
        first = False
        _rt.copy(r, at, x, 0, len(x))
        at += len(x)
    return _rt.str_done(r)


def pys_str_split(s: str, sep: str, maxsplit: int) -> list[str]:
    # maxsplit < 0: no limit
    out: list[str] = []
    i = 0
    n = len(s)
    left = maxsplit if maxsplit >= 0 else 9223372036854775807
    if _rt.null(sep):
        while True:
            i = scan_ws(s, i, n, False)
            if i >= n:
                return out
            if left == 0:
                out.append(s[i:])  # the rest, as it is
                return out
            left -= 1
            j = scan_ws(s, i, n, True)
            out.append(s[i:j])
            i = j
    if len(sep) == 0:
        raise ValueError("empty separator")
    c = _rt.byte(sep, 0) if len(sep) == 1 else -1
    dense = False
    while left != 0:
        if c >= 0:
            j = _rt.find_byte(s, c, i, n)  # one byte: memchr, no search setup per part
        else:
            j = again(s, sep, i, n, 0, dense)
            dense = j < -1
            if dense:
                j = -2 - j
        if j < 0:
            break
        left -= 1
        out.append(s[i:j])
        i = j + len(sep)
    out.append(s[i:])
    return out


def pys_str_split_first(s: str, sep: str, maxsplit: int) -> str:
    # s.split(sep, maxsplit)[0] (Gen.index): pys_str_split's first part, without the list or the
    # other parts. Without sep, the first word (none: the list is empty, which [0] raises for)
    n = len(s)
    if _rt.null(sep):
        i = scan_ws(s, 0, n, False)
        if i >= n:
            raise IndexError("list index out of range")
        return s[i:] if maxsplit == 0 else s[i : scan_ws(s, i, n, True)]
    if len(sep) == 0:
        raise ValueError("empty separator")
    j = search(s, sep, 0, n) if maxsplit != 0 else -1
    return s[:j] if j >= 0 else s  # (no sep: s itself, as CPython's list holds it)


def pys_str_rsplit(s: str, sep: str, maxsplit: int) -> list[str]:
    # split from the right; the parts stay in order
    out: list[str] = []
    j = len(s)
    left = maxsplit if maxsplit >= 0 else 9223372036854775807
    if _rt.null(sep):
        while True:
            while j > 0:
                c = _rt.byte(s, _rt.wrap_sub(j, 1))
                b = (1 if ws(c) else -1) if c < 128 else wsback(s, j)
                if b < 0:
                    break
                j = _rt.wrap_sub(j, b)
            if j <= 0:
                break
            if left == 0:
                out.append(s[:j])
                break
            left -= 1
            i = j
            while i > 0:
                c = _rt.byte(s, _rt.wrap_sub(i, 1))
                b = (1 if ws(c) else -1) if c < 128 else wsback(s, i)
                if b > 0:
                    break
                i = _rt.wrap_add(i, b)
            out.append(s[i:j])
            j = i
    else:
        if len(sep) == 0:
            raise ValueError("empty separator")
        while left != 0:
            i = rsearch(s, sep, 0, j)
            if i < 0:
                break
            left -= 1
            out.append(s[i + len(sep) : j])
            j = i
        out.append(s[:j])
    out.reverse()
    return out


def eol(s: str, i: int) -> int:
    # the length of the line break at i, 0 if none
    c = _rt.byte(s, i)
    left = len(s) - i
    if c == 13:
        return 2 if left > 1 and _rt.byte(s, i + 1) == 10 else 1
    if c == 10 or c == 11 or c == 12 or (c >= 28 and c <= 30):
        return 1
    if c == 194 and left > 1 and _rt.byte(s, i + 1) == 133:
        return 2  # U+0085
    if c == 226 and left > 2 and _rt.byte(s, i + 1) == 128 and (_rt.byte(s, i + 2) == 168 or _rt.byte(s, i + 2) == 169):
        return 3  # U+2028, U+2029
    return 0


def pys_str_splitlines(s: str, keep: int) -> list[str]:
    out: list[str] = []
    i = 0
    st = 0
    while i < len(s):
        c = _rt.byte(s, i)
        if c > 30 and c != 194 and c != 226:
            i += 1  # no line break starts with c
            continue
        k = eol(s, i)
        if k == 0:
            i += 1
            continue
        out.append(s[st : i + (k if keep != 0 else 0)])
        i += k
        st = i
    if st < len(s):
        out.append(s[st:])
    return out


# ---------- os.path: posixpath's string functions ----------
# CPython 3.13's posixpath (and genericpath), step for step, on the bytes of a str: "/" and "."
# are single bytes that occur in no other character's encoding.


def pys_getcwd() -> str: ...


def pys_path_join(a: str, b: str) -> str:
    # os.path.join(a, b), as posixpath.join steps through its parts: b alone if it is absolute
    # or a is empty, else a, a "/" unless a ends with one, and b
    if len(a) == 0 or (len(b) > 0 and _rt.byte(b, 0) == 47):
        return b
    if _rt.byte(a, len(a) - 1) == 47:
        return a + b
    n = len(a)
    r = _rt.str_new(_rt.wrap_add(_rt.wrap_add(n, 1), len(b)))
    _rt.copy(r, 0, a, 0, n)
    _rt.str_put(r, n, 47)
    _rt.copy(r, _rt.wrap_add(n, 1), b, 0, len(b))
    return _rt.str_done(r)


def last_part(p: str) -> int:
    # p.rfind("/") + 1: where p's last component starts
    i = len(p)
    while i > 0 and _rt.byte(p, i - 1) != 47:
        i -= 1
    return i


def path_head(p: str, i: int) -> str:
    # split()'s and dirname()'s head of p, whose last component starts at i: p[:i] without its
    # trailing slashes, unless it is slashes only
    j = i
    while j > 0 and _rt.byte(p, j - 1) == 47:
        j -= 1
    return p[:i] if j == 0 else p[:j]


def pys_path_basename(p: str) -> str:
    return p[last_part(p) :]


def pys_path_dirname(p: str) -> str:
    return path_head(p, last_part(p))


def pys_path_split(p: str) -> tuple[str, str]:
    i = last_part(p)
    return (path_head(p, i), p[i:])


def pys_path_splitext(p: str) -> tuple[str, str]:
    # genericpath._splitext: at the last dot of the last component, unless only dots precede it
    i = last_part(p)
    d = len(p) - 1
    while d >= i and _rt.byte(p, d) != 46:
        d -= 1
    k = i
    while k < d and _rt.byte(p, k) == 46:
        k += 1
    if k < d:
        return (p[:d], p[d:])
    return (p, "")


def pys_path_isabs(p: str) -> int:
    return 1 if len(p) > 0 and _rt.byte(p, 0) == 47 else 0


def pys_path_normpath(p: str) -> str:
    n = len(p)
    if n == 0:
        return "."
    # splitroot(): no root, "/" for one leading slash or three and more, "//" for exactly two
    root = 0
    if _rt.byte(p, 0) == 47:
        root = 2 if n >= 2 and _rt.byte(p, 1) == 47 and (n == 2 or _rt.byte(p, 2) != 47) else 1
    comps: list[str] = []
    i = root
    while i <= n:
        j = _rt.find_byte(p, 47, i, n)
        if j < 0:
            j = n
        m = j - i
        if m == 0 or (m == 1 and _rt.byte(p, i) == 46):
            pass  # ("" and ".")
        elif not (m == 2 and _rt.byte(p, i) == 46 and _rt.byte(p, i + 1) == 46) or (root == 0 and len(comps) == 0) or (len(comps) > 0 and comps[-1] == ".."):
            comps.append(p[i:j])
        elif len(comps) > 0:
            comps.pop()  # (".." after a name; at the root it is dropped)
        i = j + 1
    out = p[:root] + "/".join(comps)
    return out if len(out) > 0 else "."


def pys_path_abspath(p: str) -> str:
    if len(p) == 0 or _rt.byte(p, 0) != 47:
        p = pys_path_join(pys_getcwd(), p)
    return pys_path_normpath(p)


def path_parts(p: str) -> list[str]:
    # relpath()'s p.lstrip("/").split("/") of an abspath() p, [] where nothing follows the slashes
    out: list[str] = []
    n = len(p)
    i = 0
    while i < n and _rt.byte(p, i) == 47:
        i += 1
    while i < n:
        j = _rt.find_byte(p, 47, i, n)
        if j < 0:
            j = n
        out.append(p[i:j])
        i = j + 1
    return out


def pys_path_relpath(p: str, start: str) -> str:
    if len(p) == 0:
        raise ValueError("no path specified")
    a = path_parts(pys_path_abspath(start))
    b = path_parts(pys_path_abspath(p))
    i = 0
    while i < len(a) and i < len(b) and a[i] == b[i]:
        i += 1
    out: list[str] = []
    for _ in range(len(a) - i):
        out.append("..")
    for k in range(i, len(b)):
        out.append(b[k])
    return "/".join(out) if len(out) > 0 else "."


def pys_path_commonprefix(m: list[str]) -> str:
    # genericpath.commonprefix: the characters that the least and the greatest str share at their
    # starts (bytes order strs as their code points do)
    if len(m) == 0:
        return ""
    lo = m[0]
    hi = m[0]
    for x in m:
        if x < lo:
            lo = x
        if x > hi:
            hi = x
    n = len(lo)  # (lo <= hi: hi is no proper prefix of lo)
    i = 0
    while i < n and i < len(hi) and _rt.byte(lo, i) == _rt.byte(hi, i):
        i += 1
    while i > 0 and i < n and (_rt.byte(lo, i) & 192) == 128:
        i -= 1  # (inside a character whose bytes differ later: back to its first byte)
    return lo[:i]


def pys_path_splitdrive(p: str) -> tuple[str, str]:
    # posixpath.splitdrive: a POSIX path has no drive
    return ("", p)


def pys_path_commonpath(m: list[str]) -> str:
    # posixpath.commonpath: the components that every path starts with, joined, without the empty
    # and the "." ones, after a slash where the paths are absolute
    if len(m) == 0:
        raise ValueError("commonpath() arg is an empty sequence")
    isabs = pys_path_isabs(m[0])
    for p in m:
        if pys_path_isabs(p) != isabs:
            raise ValueError("Can't mix absolute and relative paths")
    common: list[str] = []
    for c in path_parts(m[0]):
        if len(c) > 0 and c != ".":
            common.append(c)
    n = len(common)
    for k in range(1, len(m)):
        i = 0
        for c in path_parts(m[k]):
            if len(c) > 0 and c != ".":
                if i == n or common[i] != c:
                    break
                i += 1
        n = i
    out: list[str] = []
    for i in range(n):
        out.append(common[i])
    return "/" + "/".join(out) if isabs == 1 else "/".join(out)


# ---------- dict hashing ----------
# The hash of a str and the mix of an int's bits that the dicts and sets below use. The
# arithmetic wraps, as C's unsigned arithmetic does, and the shifts are logical.


def pys_hash_str(s: str) -> int:
    # FNV-1a over the bytes, with the high bits folded into the low ones that pick a slot
    h = 1469598103934665603
    for i in range(len(s)):
        h = _rt.wrap_mul(h ^ _rt.byte(s, i), 1099511628211)
    return h ^ _rt.lshr(h, 29)


def pys_hash_int(k: int) -> int:
    # a round of SplitMix64's mixer (0xBF58476D1CE4E5B9 is -4658895280553007687 as a 64-bit int)
    h = _rt.wrap_mul(k ^ _rt.lshr(k, 30), -4658895280553007687)
    return h ^ _rt.lshr(h, 31)


# ---------- int and its text: str(i) and int(s, base) ----------
# The digits are written and read here, and so are the two steps that int() and float() of a str
# share: what a str that is not ASCII becomes first (pys_num_ascii), and the error for a str that
# is no number (pys_int_badlit and pys_float_badlit, which do not return). runtime.c's float()
# and mpz/'s int() past 64 bits call them too.


def pys_str_int(v: int) -> str:
    # str(v). The digits of |v|, an unsigned 64-bit pattern (-2**63's is its own), are counted
    # and then written from the last one. The arithmetic wraps where it cannot overflow, so
    # that nothing here raises but the allocation
    neg = 1 if v < 0 else 0
    u = _rt.wrap_sub(0, v) if v < 0 else v
    n = neg
    q = u
    while True:
        n = _rt.wrap_add(n, 1)
        q = _rt.udiv(q, 10)
        if q == 0:
            break
    r = _rt.str_new(n)
    if neg != 0:
        _rt.str_put(r, 0, 45)
    for i in range(n - 1, neg - 1, -1):
        _rt.str_put(r, i, _rt.wrap_add(48, _rt.urem(u, 10)))
        u = _rt.udiv(u, 10)
    return _rt.str_done(r)


def numws(c: int) -> bool:
    # the whitespace that int() and float() strip around a number, and no other
    return c == 32 or (c >= 9 and c <= 13)


def digitv(c: int) -> int:
    # the value of byte c as a digit of a base up to 36, or 99. Both readings are computed and
    # one is selected: a branch on digit or letter is mispredicted for hex digits
    d = _rt.wrap_sub(c, 48)
    a = _rt.wrap_sub(c | 32, 87)
    if a < 10 or a > 35:
        a = 99
    return d if d >= 0 and d < 10 else a


def decimal_value(cp: int) -> int:
    # the value of code point cp as a decimal digit (str.isdecimal(): runtime.c's
    # pys_unicode_flags's 4), else -1. Unicode assigns decimal digits only in runs of ten, 0 to 9,
    # in order (a stability policy), and a run may follow another: a digit's value is its
    # distance, modulo ten, from the first of the digits that lead up to it
    if pys_unicode_flags(cp) & 4 == 0:
        return -1
    k = cp
    while pys_unicode_flags(k - 1) & 4 != 0:
        k -= 1
    return _rt.urem(cp - k, 10)


def pys_num_ascii(s: str) -> str:
    # CPython's first step for int() and float() of a str (_PyUnicode_TransformDecimalAndSpaceToASCII):
    # an ASCII str is itself; else a Unicode space becomes " ", a decimal digit its ASCII digit,
    # and any other character "?", where the text then ends. The characters are uchar's: a byte
    # that begins no UTF-8 sequence is chr() of it, as in CPython
    n = len(s)
    i = 0
    while i < n and _rt.byte(s, i) < 128:
        i += 1
    if i == n:
        return s
    b = _rt.local("Buf")
    buf_open(b)
    pys_rt_put(b, str_bytes(s), i)
    while i < n:
        c = _rt.byte(s, i)
        if c < 128:
            put_char(b, c)
            i += 1
            continue
        ch = uchar(s, i, n)
        cp = _rt.lshr(ch, 3)
        o = 63
        if uspace(cp):
            o = 32
        else:
            d = decimal_value(cp)
            if d >= 0:
                o = 48 + d
        put_char(b, o)
        if o == 63:
            break
        i += ch & 7
    return buf_done(b)


@_rt.cold
def badlit(what: str, base: int, s: str) -> None:
    # raise ValueError(what: repr(s)): int()'s (base >= 0) names the base and shows 200
    # characters of the repr at most (CPython's %.200R), float()'s all of it
    b = _rt.local("Buf")
    buf_open(b)
    pys_rt_repr_str(b, s)
    r = buf_done(b)
    if base < 0:
        raise ValueError(what + ": " + r)
    n = len(r)
    i = 0
    k = 0
    while i < n and k < 200:
        i += uchar(r, i, n) & 7
        k += 1
    if i < n:
        r = pys_str(str_bytes(r), i)
    raise ValueError(what + " with base " + str(base) + ": " + r)


def pys_int_badlit(s: str, base: int) -> None:
    badlit("invalid literal for int()", base, s)


def pys_float_badlit(s: str) -> None:
    badlit("could not convert string to float", -1, s)


def pys_int_str(s: str, base: int) -> int:
    # int(s, base): CPython's PyLong_FromString on the ASCII form of s, with its checks in its
    # order. Base 0 takes the base from a prefix, and then only 0 may begin with a 0 (octal)
    if base != 0 and (base < 2 or base > 36):
        raise ValueError("int() base must be >= 2 and <= 36, or 0")
    t = pys_num_ascii(s) if nonascii(s) else s
    p = 0
    e = len(t)
    while p < e and numws(_rt.byte(t, p)):
        p += 1
    while e > p and numws(_rt.byte(t, e - 1)):
        e -= 1
    neg = False
    if p < e and (_rt.byte(t, p) == 43 or _rt.byte(t, p) == 45):
        neg = _rt.byte(t, p) == 45
        p += 1
    b = base
    if e - p >= 2 and _rt.byte(t, p) == 48:
        x = _rt.byte(t, p + 1) | 32
        pb = 16 if x == 120 else 8 if x == 111 else 2 if x == 98 else 0
        if pb != 0 and (b == 0 or b == pb):
            b = pb
            p += 2
            if p < e and _rt.byte(t, p) == 95:
                p += 1
    octal = False
    if b == 0:
        b = 10
        octal = p < e and _rt.byte(t, p) == 48
    # The value is gathered below zero, where -2**63 has room. lim is the least it may be, and
    # digit d fits where acc * b - d >= lim, which cut and rest (|lim| divided by b) decide
    # without a division for each digit. A digit that does not fit leaves acc as it is
    lim = -9223372036854775807 - 1 if neg else -9223372036854775807
    cut = _rt.wrap_sub(0, _rt.udiv(_rt.wrap_sub(0, lim), b))
    rest = _rt.urem(_rt.wrap_sub(0, lim), b)
    acc = 0
    nd = 0
    ovf = False
    prev = 0
    q = p
    while q < e:  # digits, with single underscores between them
        c = _rt.byte(t, q)
        d = digitv(c)
        if d < b:
            nd += 1
            if acc < cut or (acc == cut and d > rest):
                ovf = True
            else:
                acc = _rt.wrap_sub(_rt.wrap_mul(acc, b), d)
        elif c != 95 or q == p or prev == 95:
            break
        prev = c
        q += 1
    while q < e and numws(_rt.byte(t, q)):  # whitespace before a NUL, where CPython's C string ends
        q += 1
    if nd == 0 or prev == 95 or (q < e and _rt.byte(t, q) != 0):
        pys_int_badlit(s, base)
    if b & (b - 1) != 0 and nd > 4300:  # CPython's limit for its quadratic conversion
        raise ValueError(f"Exceeds the limit (4300 digits) for integer string conversion: value has {nd} digits; use sys.set_int_max_str_digits() to increase the limit")
    if q < e or (octal and acc != 0):
        pys_int_badlit(s, base)
    if ovf:
        raise OverflowError("int() result does not fit in 64 bits")
    return acc if neg else _rt.wrap_sub(0, acc)


# ---------- formatting: f"{x:spec}" ----------
# CPython's format-spec mini-language for int (and bool), float and str:
# [[fill]align][sign][z][#][0][width][grouping][.precision][type]. Widths count code points.
# runtime.c's pys_format calls these by the value's type (other types accept only an empty spec),
# and the digits of a float come from runtime.c's pys_fmt_float, which uses snprintf.


def pys_fmt_float(m: float, ty: int, prec: int, alt: int) -> str: ...


def uoff(s: str, k: int) -> int:
    # the byte offset of character k, as uchar reads characters
    n = len(s)
    i = 0
    while i < n and k > 0:
        i += 1 if _rt.byte(s, i) < 128 else uchar(s, i, n) & 7
        k -= 1
    return i


def utf8(c: int) -> str:
    # code point c in UTF-8 (chr(c) is the byte itself below 256)
    if c < 128:
        return chr(c)
    return utf8_wide(c)


def among(c: int, cs: str) -> bool:
    # whether byte c is one of cs, or the end of the spec (0), as strchr finds C's terminator
    return c == 0 or _rt.find_byte(cs, c, 0, len(cs)) >= 0


def ucode(s: str, i: int) -> int:
    # the code point of the character at byte i, as uchar reads it (a byte that begins none is
    # the character chr() makes of it)
    return uchar(s, i, len(s)) >> 3


def spec_digit(s: str, i: int, n: int) -> int:
    # the value of the character at byte i of format spec s (of n bytes) as a decimal digit of a
    # width or precision, or -1: an ASCII digit or another Unicode decimal digit, as CPython's
    # get_integer reads them (Py_UNICODE_TODECIMAL, #514)
    c = _rt.byte(s, i)
    if c < 128:
        return c - 48 if digit(c) else -1
    return decimal_value(uchar(s, i, n) >> 3)


def tych(c: int) -> str:
    # a presentation type in a message, as CPython writes it: '\\x%x' outside 33..127
    if c > 32 and c < 128:
        return chr(c)
    h = ""
    q = c
    while True:
        h = "0123456789abcdef"[q % 16] + h
        q = q // 16
        if q == 0:
            break
    return "\\x" + h


def known(c: int, cs: str) -> bool:
    # whether code point c is one of the ASCII codes cs
    return c > 0 and c < 128 and _rt.find_byte(cs, c, 0, len(cs)) >= 0


def tyname(kind: int) -> str:
    return "int" if kind == 0 or kind == 4 else "bool" if kind == 1 else "float" if kind == 2 else "str"


def group(dg: str, sep: int, every: int, minw: int) -> str:
    # digits with a separator every `every` of them, zero-padded (separators included) to minw
    n = len(dg)
    z = 0
    total = n + ((n - 1) // every if sep != 0 else 0)
    while total < minw:
        z += 1
        total = n + z + ((n + z - 1) // every if sep != 0 else 0)
    r = _rt.str_new(total)
    at = 0
    for i in range(n + z):
        _rt.str_put(r, at, 48 if i < z else _rt.byte(dg, i - z))
        at += 1
        if sep != 0 and (n + z - i - 1) % every == 0 and i < n + z - 1:
            _rt.str_put(r, at, sep)
            at += 1
    return _rt.str_done(r)


def zero(t: str) -> bool:
    # whether the digits of t, up to an exponent or %, are all zero
    for i in range(len(t)):
        c = _rt.byte(t, i)
        if c == 101 or c == 69 or c == 37:
            return True
        if c >= 49 and c <= 57:
            return False
    return True


def fmt(kind: int, iv: int, fv: float, sv: str, spec: str) -> str:
    # kind: 0 int, 1 bool, 2 float, 3 str (iv, fv or sv is the value), 4 an int past 64 bits:
    # its sign in iv (-1 or 1) and its magnitude's digits in sv, in the base of the spec's type
    # (pys_big_format, which formats the float types and 'c' itself)
    n = len(spec)
    p = 0
    fill = " "
    align = 0
    fillset = False
    cl = uoff(spec, 1)
    if cl > 0 and cl < n and _rt.byte(spec, cl) != 0 and among(_rt.byte(spec, cl), "<>=^"):
        fill = spec[:cl]
        fillset = True
        align = _rt.byte(spec, cl)
        p = cl + 1
    elif n > 0 and _rt.byte(spec, 0) != 0 and among(_rt.byte(spec, 0), "<>=^"):
        align = _rt.byte(spec, 0)
        p = 1
    sign = 0
    if p < n and (_rt.byte(spec, p) == 43 or _rt.byte(spec, p) == 45 or _rt.byte(spec, p) == 32):
        sign = _rt.byte(spec, p)
        p += 1
    zneg = False
    if p < n and _rt.byte(spec, p) == 122:
        zneg = True
        p += 1
    alt = False
    if p < n and _rt.byte(spec, p) == 35:
        alt = True
        p += 1
    numeric = kind != 3
    if p < n and _rt.byte(spec, p) == 48:
        # zero padding: fill '0', and '=' alignment for numbers
        if not fillset:
            fill = "0"
            if align == 0 and numeric:
                align = 61
        p += 1
    width = 0
    while p < n and spec_digit(spec, p, n) >= 0:
        width = width * 10 + spec_digit(spec, p, n)
        p += 1 if _rt.byte(spec, p) < 128 else uchar(spec, p, n) & 7
        if width > 100000000:
            raise ValueError("Too many decimal digits in format string")
    sep = 0  # ',' then '_', as CPython reads them: a second ',' or '_' is the type, which it rejects below
    if p < n and _rt.byte(spec, p) == 44:
        sep = 44
        p += 1
    if p < n and _rt.byte(spec, p) == 95:
        if sep != 0:
            raise ValueError("Cannot specify both ',' and '_'.")
        sep = 95
        p += 1
    if p < n and _rt.byte(spec, p) == 44 and sep == 95:
        raise ValueError("Cannot specify both ',' and '_'.")
    prec = -1
    if p < n and _rt.byte(spec, p) == 46:
        p += 1
        if p >= n or spec_digit(spec, p, n) < 0:
            raise ValueError("Format specifier missing precision")
        prec = 0
        while p < n and spec_digit(spec, p, n) >= 0:
            prec = prec * 10 + spec_digit(spec, p, n)
            p += 1 if _rt.byte(spec, p) < 128 else uchar(spec, p, n) & 7
            if prec > 100000000:
                raise ValueError("Too many decimal digits in format string")
    if n - p > 1 and ulen(spec[p:]) > 1:
        raise ValueError(f"Invalid format specifier '{spec}' for object of type '{tyname(kind)}'")
    ty = ucode(spec, p) if p < n else -1  # -1: no type; an explicit NUL is 0
    if ty < 0 and kind == 3:
        ty = 115
    if ty < 0 and kind != 2:
        ty = 100
    if kind == 2 and ty < 0:
        ty = 0  # a float's default type is NUL, as in CPython
    if sep != 0 and ty != 0 and not known(ty, "defgEFG%") and not (sep == 95 and known(ty, "boxX")):
        raise ValueError(f"Cannot specify '{chr(sep)}' with '{tych(ty)}'.")
    body = ""
    pre = 0  # bytes of sign and prefix, before '=' padding
    if kind == 3:
        if ty != 115:
            raise ValueError(f"Unknown format code '{tych(ty)}' for object of type 'str'")
        if sign != 0:
            raise ValueError("Space not allowed in string format specifier" if sign == 32 else "Sign not allowed in string format specifier")
        if zneg:
            raise ValueError("Negative zero coercion (z) not allowed in string format specifier")
        if alt:
            raise ValueError("Alternate form (#) not allowed in string format specifier")
        if align == 61:
            raise ValueError("'=' alignment not allowed in string format specifier")
        body = sv[: uoff(sv, prec)] if prec >= 0 else sv
    elif (kind <= 1 or kind == 4) and known(ty, "bcdoxXn"):
        if prec >= 0:
            raise ValueError("Precision not allowed in integer format specifier")
        if zneg:
            raise ValueError("Negative zero coercion (z) not allowed in integer format specifier")
        if ty == 99 and kind == 4:
            raise OverflowError("Python int too large to convert to C long")
        if ty == 99:
            if sign != 0:
                raise ValueError("Sign not allowed with integer format specifier 'c'")
            if alt:
                raise ValueError("Alternate form (#) not allowed with integer format specifier 'c'")
            if iv < 0 or iv > 1114111:
                raise OverflowError("%c arg not in range(0x110000)")
            body = utf8(iv)
        else:
            base = 2 if ty == 98 else 8 if ty == 111 else 16 if ty == 120 or ty == 88 else 10
            digits = sv
            if kind != 4:
                hexd = "0123456789ABCDEF" if ty == 88 else "0123456789abcdef"
                u = _rt.wrap_sub(0, iv) if iv < 0 else iv  # |iv| as an unsigned 64-bit pattern
                nd = 0
                q = u
                while True:
                    nd += 1
                    q = _rt.udiv(q, base)
                    if q == 0:
                        break
                dg = _rt.str_new(nd)
                for i in range(nd):
                    _rt.str_put(dg, nd - 1 - i, _rt.byte(hexd, _rt.urem(u, base)))
                    u = _rt.udiv(u, base)
                digits = _rt.str_done(dg)
            head = "-" if iv < 0 else chr(sign) if sign == 43 or sign == 32 else ""
            if alt and base != 10:
                head = head + "0" + ("X" if ty == 88 else "x" if ty == 120 else chr(ty))
            pre = len(head)
            minw = width - pre if fill == "0" and align == 61 else 0
            body = head + group(digits, sep, 3 if base == 10 else 4, minw)
    else:
        # a float, or an int with a float type
        x = fv if kind == 2 else float(iv)
        if (ty != 0 or kind != 2) and not known(ty, "eEfFgGn%"):
            raise ValueError(f"Unknown format code '{tych(ty)}' for object of type '{tyname(kind)}'")
        neg = math.copysign(1.0, x) < 0.0 and not math.isnan(x)
        m = -x if neg else x
        t = pys_fmt_float(m, ty, prec, 1 if alt else 0)
        if zneg and neg and not math.isinf(m) and zero(t):
            neg = False  # z: no "-0" after rounding
        head = "-" if neg else chr(sign) if sign == 43 or sign == 32 else ""
        pre = len(head)
        ip = 0  # the integer digits
        while ip < len(t) and digit(_rt.byte(t, ip)):
            ip += 1
        minw = width - pre - (len(t) - ip) if fill == "0" and align == 61 else 0
        body = head + (group(t[:ip], sep, 3, minw) if ip > 0 else "0" * minw) + t[ip:]
    if align == 0:
        align = 62 if numeric else 60
    ln = ulen(body)
    if ln >= width:
        return body
    gap = width - ln
    f = len(fill)
    if gap > (9223372036854775807 - len(body)) // f:
        raise MemoryError
    # the result is built in place, with '=' padding after the sign and prefix (pre)
    left = 0 if align == 60 else gap // 2 if align == 94 else gap
    hd = pre if align == 61 else 0
    r = _rt.str_new(len(body) + gap * f)
    _rt.copy(r, 0, body, 0, hd)
    fillrun(r, hd, fill, left)
    _rt.copy(r, hd + left * f, body, hd, len(body) - hd)
    fillrun(r, left * f + len(body), fill, gap - left)
    return _rt.str_done(r)


def pys_format_str(s: str, spec: str) -> str:
    return fmt(3, 0, 0.0, s, spec)


def pys_format_int(v: int, isbool: int, spec: str) -> str:
    return fmt(1 if isbool != 0 else 0, v, 0.0, "", spec)


def pys_format_float(x: float, spec: str) -> str:
    return fmt(2, 0, x, "", spec)


def pys_format_bigdigits(neg: int, digits: str, spec: str) -> str:
    # an int past 64 bits (pys_big_format): its sign and its magnitude's digits
    return fmt(4, -1 if neg != 0 else 1, 0.0, digits, spec)
