"""Lists: a part of the runtime written in the subset, which runtime.py names.

Sections:
    lists: the header and its item array (runtime.c's List)

tools/split_runtime.py writes this docstring and the imports below it from its table of
sections; run it with --fix after adding a section or using a name of another part.
"""
import _rt

from runtime_py.scalars import pys_range_len
from runtime_py.sets import pys_mpz_cmp
from runtime_py.descriptors import (
    big_eq, eq_resolve, eqitem, eqpair_walk, opv, pys_obj_cmp, pys_rt_list_item_eq, pys_rt_ocls,
    pys_str_float, sign, vtuple_items,
)
from runtime_py.dynamic import pys_dyn_eq
from runtime_py.arithmetic import pys_big_cmp, pys_big_cmp_float, pys_big_str, pys_cmp_if
from runtime_py.strs import pys_rt_raw, pys_str_cmp, pys_str_eq, str_bytes


# ---------- lists: the header and its item array (runtime.c's List) ----------
# The layout, the inline items of a short scanned list, the sentinels of an emptied list and the
# kinds of item arrays are described with runtime.c's lists. This code reads and writes the
# header through its fields (_rt.get, _rt.set) and the items as words (_rt.word, _rt.put), which
# nothing checks: an index it passes is one it has tested. A list's identity or promoting-int
# companion (ids) exists only in a program that opts in to one, which pys_rt_opt_in() tells, as
# runtime.c's opt_in() does: a plain AOT program's build drops what follows that test. The test
# is written out where it is made (ids is not null, and the program opts in), as runtime.c
# writes l->ids && opt_in(): LLVM then branches on it as it did there.


def pys_alloc(n: int) -> _rt.Ptr: ...
def pys_alloc_atomic(n: int) -> _rt.Ptr: ...
def pys_rt_oom() -> None: ...
def pys_rt_opt_in() -> int: ...
def pys_rt_heap_atomic(a: _rt.Ptr) -> int: ...
def pys_rt_list_box(value: int, kind: int) -> int: ...


# The sentinels of an emptied list (cap 0), constants whose addresses are what matters. Its items
# are empty_list, or empty_atomic where its item array was atomic, or empty_inline where its items
# were inline in its header, so that the next items go where they went before. Its identity
# companion is the sentinel of its kind, whose one word is that kind (1 int, 2 float, 3 promoting
# ints, 9 and 10 an optional int and float). Nothing writes them: a store there faults, in the
# machine as in the CPython model, and a copy or fill of no bytes writes nothing. tools/rtcheck.py
# checks that an emptied list has its kind's, and tools/listprobe.c that each keeps its word
@_rt.inline
def pys_rt_empty_list() -> _rt.Ptr:
    return _rt.const("empty_list", 0)


@_rt.inline
def pys_rt_empty_atomic() -> _rt.Ptr:
    return _rt.const("empty_atomic", 0)


@_rt.inline
def pys_rt_empty_inline() -> _rt.Ptr:
    return _rt.const("empty_inline", 0)


@_rt.inline
def pys_rt_empty_identity(kind: int) -> _rt.Ptr:
    if kind & 8 != 0:
        if kind & 3 == 1:
            return _rt.const("empty_identity_optint", 9)
        return _rt.const("empty_identity_optfloat", 10)
    if kind & 3 == 1:
        return _rt.const("empty_identity_int", 1)
    if kind & 3 == 2:
        return _rt.const("empty_identity_float", 2)
    return _rt.const("empty_identity_big", 3)


@_rt.inline
def pys_rt_atomic_items(a: _rt.Ptr) -> int:
    # is the item array a atomic? the sentinel of an atomic array is, else its kind is the page
    # map's, which runtime.c reads for the collector
    if a is pys_rt_empty_atomic():
        return 1
    return pys_rt_heap_atomic(a)


@_rt.unchecked
def list_inline(l: _rt.Ptr) -> _rt.Ptr:
    # the items that a scanned list of at most 4 keeps in its header's own object, after the header
    return _rt.offset(l, _rt.sizeof("List"))


@_rt.unchecked
def pys_list_empty(l: _rt.Ptr) -> None:
    # detach an empty list's historical storage without allocating: it keeps the kind of its
    # items in the sentinel it is left with (cap 0 during a sort: that marker stays)
    if _rt.get(l, "List.cap") != 0:
        a = _rt.getp(l, "List.a")
        if a is list_inline(l):
            _rt.setp(l, "List.a", pys_rt_empty_inline())  # (whoever removed its items cleared their slots)
        elif pys_rt_atomic_items(a) != 0:
            _rt.setp(l, "List.a", pys_rt_empty_atomic())
        else:
            _rt.setp(l, "List.a", pys_rt_empty_list())
        _rt.set(l, "List.cap", 0)
        if not _rt.null(_rt.getp(l, "List.ids")) and pys_rt_opt_in() != 0:
            _rt.setp(l, "List.ids", pys_rt_empty_identity(_rt.word(_rt.getp(l, "List.ids"), 0)))


@_rt.unchecked
def item_array(n: int, atomic: int) -> _rt.Ptr:
    # an array of n items, of the kind asked for: atomic ones are never scanned
    return pys_alloc_atomic(n * 8) if atomic != 0 else pys_alloc(n * 8)


@_rt.unchecked
def pys_list_make(cap: int, atomic: int) -> _rt.Ptr:
    # a new empty list with room for cap items, at least 4: scanned ones of at most 4 inline
    if atomic == 0 and cap <= 4:
        # (64 bytes: the allocator's slack byte falls in the 72-byte class's last 8)
        l = pys_alloc(_rt.sizeof("List") + 32)
        _rt.set(l, "List.cap", 4)
        _rt.setp(l, "List.a", list_inline(l))
        return l
    # (the allocator adds one slack byte: the whole header, without the next size class)
    l = pys_alloc(_rt.sizeof("List") - 1)
    c = cap if cap > 4 else 4
    _rt.set(l, "List.cap", c)
    _rt.setp(l, "List.a", item_array(c, atomic))
    return l


def pys_list_new(cap: int) -> _rt.Ptr:
    return pys_list_make(cap, 0)


def pys_list_new_atomic(cap: int) -> _rt.Ptr:
    # a list[int], list[float] or list[bool]: its items are never scanned
    return pys_list_make(cap, 1)


@_rt.unchecked
def pys_list_from_const(values: _rt.Ptr, n: int) -> _rt.Ptr:
    # a large scalar literal: one copy of immutable pointer-free slots into a fresh atomic array
    if _rt.ult(1152921504606846975, n):
        pys_rt_oom()
    l = pys_list_make(n, 1)
    if n != 0:
        _rt.cpy(_rt.getp(l, "List.a"), values, n * 8)
    _rt.set(l, "List.len", n)
    return l


@_rt.unchecked
def pys_list_reserve(l: _rt.Ptr, n: int) -> None:
    # room for n items: twice the capacity at least, in an array of the kind of the one it copies.
    # (Here and below a field is read again after a call, as runtime.c reads it: a value kept in
    # a local across a call that is rarely made costs the common path a register to save)
    if n <= _rt.get(l, "List.cap"):
        return
    c = _rt.get(l, "List.cap") * 2 if _rt.get(l, "List.cap") * 2 > n else n
    if c < 4:
        c = 4
    a = _rt.nil()
    if _rt.getp(l, "List.a") is pys_rt_empty_inline() and c == 4:
        a = list_inline(l)  # (emptied, and its items fit inline again)
    else:
        a = item_array(c, pys_rt_atomic_items(_rt.getp(l, "List.a")))
        _rt.cpy(a, _rt.getp(l, "List.a"), _rt.get(l, "List.len") * 8)
        if _rt.getp(l, "List.a") is list_inline(l):
            _rt.fill(_rt.getp(l, "List.a"), 0, 32)  # (moved: the header keeps none of them)
    _rt.setp(l, "List.a", a)
    if not _rt.null(_rt.getp(l, "List.ids")) and pys_rt_opt_in() != 0:
        if c > 1152921504606846974:
            pys_rt_oom()
        ids = pys_alloc((c + 1) * 8)
        _rt.cpy(ids, _rt.getp(l, "List.ids"), (_rt.get(l, "List.len") + 1) * 8)
        _rt.setp(l, "List.ids", ids)
    _rt.set(l, "List.cap", c)


@_rt.cold
@_rt.unchecked
def list_append_boxed(l: _rt.Ptr, v: int) -> None:
    # append to a list with a companion: the item's box first, as it may allocate
    box = pys_rt_list_box(v, _rt.word(_rt.getp(l, "List.ids"), 0))
    if _rt.get(l, "List.len") == _rt.get(l, "List.cap"):
        pys_list_reserve(l, _rt.get(l, "List.len") + 1)
    n = _rt.get(l, "List.len")
    _rt.put(_rt.getp(l, "List.ids"), n + 1, box)
    _rt.put(_rt.getp(l, "List.a"), n, v)
    _rt.set(l, "List.len", n + 1)


@_rt.unchecked
def pys_list_append(l: _rt.Ptr, v: int) -> None:
    # (the ordinary append stays small enough for LLVM to inline, also in a program that opts in)
    if not _rt.null(_rt.getp(l, "List.ids")) and pys_rt_opt_in() != 0:
        list_append_boxed(l, v)
        return
    if _rt.get(l, "List.len") == _rt.get(l, "List.cap"):
        pys_list_reserve(l, _rt.get(l, "List.len") + 1)
    n = _rt.get(l, "List.len")
    _rt.set(l, "List.len", n + 1)
    _rt.put(_rt.getp(l, "List.a"), n, v)


@_rt.unchecked
def pys_list_get(l: _rt.Ptr, i: int) -> int:
    n = _rt.get(l, "List.len")
    if i < 0:
        i += n
    if i < 0 or i >= n:
        raise IndexError("list index out of range")
    return _rt.word(_rt.getp(l, "List.a"), i)


@_rt.unchecked
def pys_list_set(l: _rt.Ptr, i: int, v: int) -> None:
    n = _rt.get(l, "List.len")
    if i < 0:
        i += n
    if i < 0 or i >= n:
        raise IndexError("list assignment index out of range")
    if not _rt.null(_rt.getp(l, "List.ids")) and pys_rt_opt_in() != 0:
        # (a pending fresh identity, without an allocation; an int that fits has no entry)
        _rt.put(_rt.getp(l, "List.ids"), i + 1, 0)
        if pys_rt_big_list(l) == 0:
            _rt.put(_rt.getp(l, "List.ids"), 0, _rt.word(_rt.getp(l, "List.ids"), 0) | 4)
    _rt.put(_rt.getp(l, "List.a"), i, v)


@_rt.unchecked
def pys_list_pop(l: _rt.Ptr, i: int) -> int:
    # (a slot a list no longer uses is zeroed: the collector scans the whole array, so a stale
    # pointer there would keep the removed item alive, and a removed file open)
    if _rt.get(l, "List.len") == 0:
        raise IndexError("pop from empty list")
    n = _rt.get(l, "List.len")
    if i < 0:
        i += n
    if i < 0 or i >= n:
        raise IndexError("pop index out of range")
    v = _rt.word(_rt.getp(l, "List.a"), i)
    if not _rt.null(_rt.getp(l, "List.ids")) and pys_rt_opt_in() != 0:
        ids = _rt.getp(l, "List.ids")
        _rt.move(_rt.at(ids, i + 1), _rt.at(ids, i + 2), (_rt.get(l, "List.len") - i - 1) * 8)
        _rt.put(_rt.getp(l, "List.ids"), _rt.get(l, "List.len"), 0)
    _rt.move(_rt.at(_rt.getp(l, "List.a"), i), _rt.at(_rt.getp(l, "List.a"), i + 1), (_rt.get(l, "List.len") - i - 1) * 8)
    n = _rt.get(l, "List.len") - 1
    _rt.set(l, "List.len", n)
    _rt.put(_rt.getp(l, "List.a"), n, 0)
    if _rt.get(l, "List.len") == 0:
        pys_list_empty(l)
    return v


@_rt.unchecked
def pys_list_del(l: _rt.Ptr, i: int) -> None:
    n = _rt.get(l, "List.len")
    if i < 0:
        i += n
    if i < 0 or i >= n:
        raise IndexError("list assignment index out of range")
    pys_list_pop(l, i)


@_rt.unchecked
def pys_list_insert(l: _rt.Ptr, i: int, v: int) -> None:
    if i < 0:
        i += _rt.get(l, "List.len")
        if i < 0:
            i = 0
    if i > _rt.get(l, "List.len"):
        i = _rt.get(l, "List.len")
    box = pys_rt_list_box(v, _rt.word(_rt.getp(l, "List.ids"), 0)) if not _rt.null(_rt.getp(l, "List.ids")) and pys_rt_opt_in() != 0 else 0
    pys_list_reserve(l, _rt.get(l, "List.len") + 1)
    if not _rt.null(_rt.getp(l, "List.ids")) and pys_rt_opt_in() != 0:
        ids = _rt.getp(l, "List.ids")
        _rt.move(_rt.at(ids, i + 2), _rt.at(ids, i + 1), (_rt.get(l, "List.len") - i) * 8)
        _rt.put(_rt.getp(l, "List.ids"), i + 1, box)
    _rt.move(_rt.at(_rt.getp(l, "List.a"), i + 1), _rt.at(_rt.getp(l, "List.a"), i), (_rt.get(l, "List.len") - i) * 8)
    _rt.put(_rt.getp(l, "List.a"), i, v)
    _rt.set(l, "List.len", _rt.get(l, "List.len") + 1)


@_rt.unchecked
def pys_list_extend(l: _rt.Ptr, m: _rt.Ptr) -> None:
    identity_pair(l, m)
    n = _rt.get(m, "List.len")
    pys_list_reserve(l, _rt.get(l, "List.len") + n)
    if not _rt.null(_rt.getp(l, "List.ids")) and pys_rt_opt_in() != 0:
        ids = _rt.at(_rt.getp(l, "List.ids"), _rt.get(l, "List.len") + 1)
        if _rt.null(_rt.getp(m, "List.ids")):
            _rt.fill(ids, 0, n * 8)  # (m's ints fit)
        else:
            _rt.cpy(ids, _rt.at(_rt.getp(m, "List.ids"), 1), n * 8)
    _rt.cpy(_rt.at(_rt.getp(l, "List.a"), _rt.get(l, "List.len")), _rt.getp(m, "List.a"), n * 8)
    _rt.set(l, "List.len", _rt.get(l, "List.len") + n)


@_rt.unchecked
def span_lo(lo: int, n: int) -> int:
    # a slice's lower bound within 0..n (-2**63: omitted), and span_hi its upper one
    if lo == -9223372036854775807 - 1:
        return 0
    if lo < 0:
        lo += n
        return 0 if lo < 0 else lo
    return n if lo > n else lo


@_rt.unchecked
def span_hi(hi: int, n: int) -> int:
    if hi == -9223372036854775807 - 1:
        return n
    if hi < 0:
        hi += n
        return 0 if hi < 0 else hi
    return n if hi > n else hi


@_rt.unchecked
def pys_list_slice(l: _rt.Ptr, lo: int, hi: int) -> _rt.Ptr:
    n = _rt.get(l, "List.len")
    lo = span_lo(lo, n)
    hi = span_hi(hi, n)
    if hi < lo:
        hi = lo
    if not _rt.null(_rt.getp(l, "List.ids")) and pys_rt_opt_in() != 0:
        pys_list_identity(l, _rt.word(_rt.getp(l, "List.ids"), 0))
    r = pys_list_make(hi - lo, pys_rt_atomic_items(_rt.getp(l, "List.a")))
    if not _rt.null(_rt.getp(l, "List.ids")) and pys_rt_opt_in() != 0:
        ids = _rt.getp(l, "List.ids")
        pys_list_identity(r, _rt.word(ids, 0))
        _rt.cpy(_rt.at(_rt.getp(r, "List.ids"), 1), _rt.at(ids, lo + 1), (hi - lo) * 8)
    _rt.cpy(_rt.getp(r, "List.a"), _rt.at(_rt.getp(l, "List.a"), lo), (hi - lo) * 8)
    _rt.set(r, "List.len", hi - lo)
    return r


def pys_list_copy(l: _rt.Ptr) -> _rt.Ptr:
    return pys_list_slice(l, -9223372036854775807 - 1, -9223372036854775807 - 1)


@_rt.unchecked
def pys_list_clear(l: _rt.Ptr) -> None:
    n = _rt.get(l, "List.len")
    _rt.fill(_rt.getp(l, "List.a"), 0, n * 8)
    if not _rt.null(_rt.getp(l, "List.ids")) and pys_rt_opt_in() != 0:
        _rt.fill(_rt.at(_rt.getp(l, "List.ids"), 1), 0, n * 8)
    _rt.set(l, "List.len", 0)
    pys_list_empty(l)


@_rt.unchecked
def slice_step(st: int) -> int:
    # a slice's step, as CPython's PySlice_AdjustIndices takes it; slice_lo and slice_count then
    # give the first index and the number of items of [lo:hi:st] in a sequence of m (-2**63: omitted)
    if st == 0:
        raise ValueError("slice step cannot be zero")
    return -9223372036854775807 if st < -9223372036854775807 else st


@_rt.unchecked
def slice_lo(lo: int, st: int, m: int) -> int:
    if lo == -9223372036854775807 - 1:
        return m - 1 if st < 0 else 0
    if lo < 0:
        lo += m
        if lo < 0:
            return -1 if st < 0 else 0
        return lo
    if lo >= m:
        return m - 1 if st < 0 else m
    return lo


@_rt.unchecked
def slice_count(lo: int, hi: int, st: int, m: int) -> int:
    if hi == -9223372036854775807 - 1:
        hi = -1 if st < 0 else m
    elif hi < 0:
        hi += m
        if hi < 0:
            hi = -1 if st < 0 else 0
    elif hi >= m:
        hi = m - 1 if st < 0 else m
    if st < 0:
        return _rt.udiv(lo - hi - 1, -st) + 1 if hi < lo else 0
    return _rt.udiv(hi - lo - 1, st) + 1 if lo < hi else 0


@_rt.unchecked
def pys_list_slice_step(l: _rt.Ptr, lo: int, hi: int, st: int) -> _rt.Ptr:
    st = slice_step(st)
    lo = slice_lo(lo, st, _rt.get(l, "List.len"))
    n = slice_count(lo, hi, st, _rt.get(l, "List.len"))
    if not _rt.null(_rt.getp(l, "List.ids")) and pys_rt_opt_in() != 0:
        pys_list_identity(l, _rt.word(_rt.getp(l, "List.ids"), 0))
    r = pys_list_make(n, pys_rt_atomic_items(_rt.getp(l, "List.a")))
    if not _rt.null(_rt.getp(l, "List.ids")) and pys_rt_opt_in() != 0:
        pys_list_identity(r, _rt.word(_rt.getp(l, "List.ids"), 0))
    for i in range(n):
        _rt.put(_rt.getp(r, "List.a"), i, _rt.word(_rt.getp(l, "List.a"), lo + i * st))
        if not _rt.null(_rt.getp(l, "List.ids")) and pys_rt_opt_in() != 0:
            _rt.put(_rt.getp(r, "List.ids"), i + 1, _rt.word(_rt.getp(l, "List.ids"), lo + i * st + 1))
    _rt.set(r, "List.len", n)
    return r


@_rt.unchecked
def pys_list_set_slice(l: _rt.Ptr, lo: int, hi: int, st: int, v: _rt.Ptr) -> None:
    # l[lo:hi:st] = v: a stepped slice takes as many items as it has; a plain one moves the
    # items after it by the difference, and zeroes the slots that the list no longer uses
    n = _rt.get(l, "List.len")
    st = slice_step(st)
    lo = slice_lo(lo, st, n)
    k = slice_count(lo, hi, st, n)
    m = _rt.get(v, "List.len")
    if v is l:
        v = pys_list_copy(l)
    identity_pair(l, v)
    if st != 1:
        if m != k:
            raise ValueError("attempt to assign sequence of size " + str(m) + " to extended slice of size " + str(k))
        for i in range(k):
            _rt.put(_rt.getp(l, "List.a"), lo + i * st, _rt.word(_rt.getp(v, "List.a"), i))
            if not _rt.null(_rt.getp(l, "List.ids")) and pys_rt_opt_in() != 0:
                # (v's ints fit where it has no companion)
                box = 0 if _rt.null(_rt.getp(v, "List.ids")) else _rt.word(_rt.getp(v, "List.ids"), i + 1)
                _rt.put(_rt.getp(l, "List.ids"), lo + i * st + 1, box)
        return
    if n + m - k == 0:
        pys_list_clear(l)
        return
    if m > k:
        pys_list_reserve(l, n + m - k)
    if not _rt.null(_rt.getp(l, "List.ids")) and pys_rt_opt_in() != 0:
        ids = _rt.getp(l, "List.ids")
        _rt.move(_rt.at(ids, lo + m + 1), _rt.at(ids, lo + k + 1), (n - lo - k) * 8)
        if m < k:
            _rt.fill(_rt.at(ids, n + m - k + 1), 0, (k - m) * 8)
        if _rt.null(_rt.getp(v, "List.ids")):
            _rt.fill(_rt.at(ids, lo + 1), 0, m * 8)
        else:
            _rt.cpy(_rt.at(ids, lo + 1), _rt.at(_rt.getp(v, "List.ids"), 1), m * 8)
    a = _rt.getp(l, "List.a")
    _rt.move(_rt.at(a, lo + m), _rt.at(a, lo + k), (n - lo - k) * 8)
    if m < k:
        _rt.fill(_rt.at(a, n + m - k), 0, (k - m) * 8)
    _rt.cpy(_rt.at(a, lo), _rt.getp(v, "List.a"), m * 8)
    _rt.set(l, "List.len", n + m - k)


@_rt.unchecked
def pys_list_del_slice(l: _rt.Ptr, lo: int, hi: int, st: int) -> None:
    n = _rt.get(l, "List.len")
    st = slice_step(st)
    lo = slice_lo(lo, st, n)
    k = slice_count(lo, hi, st, n)
    w = n - k
    a = _rt.getp(l, "List.a")
    if st == 1:
        _rt.move(_rt.at(a, lo), _rt.at(a, lo + k), (n - lo - k) * 8)
        if not _rt.null(_rt.getp(l, "List.ids")) and pys_rt_opt_in() != 0:
            _rt.move(_rt.at(_rt.getp(l, "List.ids"), lo + 1), _rt.at(_rt.getp(l, "List.ids"), lo + k + 1), (n - lo - k) * 8)
    elif k != 0:
        if st < 0:
            lo += st * (k - 1)  # (the same items, first to last)
            st = -st
        w = lo
        j = 0
        i = lo
        while i < n:
            if j < k and i == lo + j * st:
                j += 1
            else:
                _rt.put(a, w, _rt.word(a, i))
                if not _rt.null(_rt.getp(l, "List.ids")) and pys_rt_opt_in() != 0:
                    _rt.put(_rt.getp(l, "List.ids"), w + 1, _rt.word(_rt.getp(l, "List.ids"), i + 1))
                w += 1
            i += 1
    _rt.fill(_rt.at(a, w), 0, k * 8)
    if not _rt.null(_rt.getp(l, "List.ids")) and pys_rt_opt_in() != 0:
        _rt.fill(_rt.at(_rt.getp(l, "List.ids"), w + 1), 0, k * 8)
    _rt.set(l, "List.len", w)
    if w == 0:
        pys_list_empty(l)


@_rt.unchecked
def pys_list_add(a: _rt.Ptr, b: _rt.Ptr) -> _rt.Ptr:
    # a + b: a new list, of atomic items where both lists' are (identities: the extends carry promoting ints')
    if (not _rt.null(_rt.getp(a, "List.ids")) and pys_rt_big_list(a) == 0) or (not _rt.null(_rt.getp(b, "List.ids")) and pys_rt_big_list(b) == 0):
        identity_pair(a, b)
    atomic = 1 if pys_rt_atomic_items(_rt.getp(a, "List.a")) != 0 and pys_rt_atomic_items(_rt.getp(b, "List.a")) != 0 else 0
    r = pys_list_make(_rt.get(a, "List.len") + _rt.get(b, "List.len"), atomic)
    pys_list_extend(r, a)
    pys_list_extend(r, b)
    return r


@_rt.unchecked
def repeat_words(a: _rt.Ptr, k: int, m: int) -> None:
    # a[0:k] repeated through a[k:m]: the copied prefix doubles, log2(m / k) copies rather than m / k
    while k < m:
        c = k if k < m - k else m - k
        _rt.cpy(_rt.at(a, k), a, c * 8)
        k += c


@_rt.unchecked
def pys_list_imul(l: _rt.Ptr, n: int) -> None:
    # xs *= n, in place
    m = _rt.get(l, "List.len")
    if n <= 0 or m == 0:
        pys_list_clear(l)
        return
    if m > _rt.sdiv(576460752303423487, n):
        raise MemoryError
    if not _rt.null(_rt.getp(l, "List.ids")) and pys_rt_opt_in() != 0:
        pys_list_identity(l, _rt.word(_rt.getp(l, "List.ids"), 0))
    pys_list_reserve(l, m * n)
    repeat_words(_rt.getp(l, "List.a"), m, m * n)
    if not _rt.null(_rt.getp(l, "List.ids")) and pys_rt_opt_in() != 0:
        repeat_words(_rt.at(_rt.getp(l, "List.ids"), 1), m, m * n)
    _rt.set(l, "List.len", m * n)


@_rt.unchecked
def pys_list_mul(a: _rt.Ptr, n: int) -> _rt.Ptr:
    # xs * n. A new list's items are zero, so one item of zero bits (0, 0.0, False, None) is not copied
    m = _rt.get(a, "List.len")
    if m == 0:
        n = 0
    if n > 0 and m > _rt.sdiv(576460752303423487, n):
        raise MemoryError
    if not _rt.null(_rt.getp(a, "List.ids")) and pys_rt_opt_in() != 0:
        pys_list_identity(a, _rt.word(_rt.getp(a, "List.ids"), 0))
    r = pys_list_make(m * n if n > 0 else 0, pys_rt_atomic_items(_rt.getp(a, "List.a")))
    if n > 0 and (m > 1 or _rt.word(_rt.getp(a, "List.a"), 0) != 0):
        _rt.cpy(_rt.getp(r, "List.a"), _rt.getp(a, "List.a"), m * 8)
        repeat_words(_rt.getp(r, "List.a"), m, m * n)
    if not _rt.null(_rt.getp(a, "List.ids")) and pys_rt_opt_in() != 0:
        pys_list_identity(r, _rt.word(_rt.getp(a, "List.ids"), 0))
        if n > 0:
            _rt.cpy(_rt.at(_rt.getp(r, "List.ids"), 1), _rt.at(_rt.getp(a, "List.ids"), 1), m * 8)
            repeat_words(_rt.at(_rt.getp(r, "List.ids"), 1), m, m * n)
    _rt.set(r, "List.len", m * n if n > 0 else 0)
    return r


@_rt.unchecked
def rev_words(a: _rt.Ptr, n: int) -> None:
    i = 0
    j = n - 1
    while i < j:
        x = _rt.word(a, i)
        _rt.put(a, i, _rt.word(a, j))
        _rt.put(a, j, x)
        i += 1
        j -= 1


@_rt.unchecked
def pys_list_reverse(l: _rt.Ptr) -> None:
    n = _rt.get(l, "List.len")
    rev_words(_rt.getp(l, "List.a"), n)
    if not _rt.null(_rt.getp(l, "List.ids")) and pys_rt_opt_in() != 0:
        rev_words(_rt.at(_rt.getp(l, "List.ids"), 1), n)


# ---- companions: pairing two lists, and the Mpzs of ints past 64 bits (runtime.c: BIGIDS)


def pys_rt_not_in_list(x: int, d: str) -> None: ...
def pys_dyn_big(lo: int, hi: _rt.Ptr) -> _rt.Ptr: ...
def pys_dyn_big_ptr(x: _rt.Ptr) -> _rt.Ptr: ...


@_rt.unchecked
def identity_pair(a: _rt.Ptr, b: _rt.Ptr) -> None:
    # before list a takes list b's items: both have their identities then, or, of promoting ints,
    # a has a companion where b has one
    if (not _rt.null(_rt.getp(a, "List.ids")) or not _rt.null(_rt.getp(b, "List.ids"))) and pys_rt_opt_in() != 0:
        kind = _rt.word(_rt.getp(a, "List.ids"), 0) if not _rt.null(_rt.getp(a, "List.ids")) else _rt.word(_rt.getp(b, "List.ids"), 0)
        if (not _rt.null(_rt.getp(a, "List.ids")) and _rt.word(_rt.getp(a, "List.ids"), 0) & 11 == 1) or (not _rt.null(_rt.getp(b, "List.ids")) and _rt.word(_rt.getp(b, "List.ids"), 0) & 11 == 1):
            kind = 1
        if kind & 3 == 3:
            if not _rt.null(_rt.getp(b, "List.ids")):
                pys_list_identity(a, kind)
            return
        pys_list_identity(a, kind)
        pys_list_identity(b, kind)


@_rt.unchecked
def pys_list_forget_identity(l: _rt.Ptr) -> None:
    # the CPython FFI twin copies every native array element back after a call: even an
    # unchanged number is a fresh Python value there
    if not _rt.null(_rt.getp(l, "List.ids")) and pys_rt_big_list(l) == 0:
        i = 0
        while i < _rt.get(l, "List.len"):
            box = pys_rt_list_box(_rt.word(_rt.getp(l, "List.a"), i), _rt.word(_rt.getp(l, "List.ids"), 0))
            _rt.put(_rt.getp(l, "List.ids"), i + 1, box)
            i += 1
        # (clears the pending mark; an emptied list's companion is its kind's sentinel, which has
        # none, and which nothing writes)
        k = _rt.word(_rt.getp(l, "List.ids"), 0)
        if k & 11 != k:
            _rt.put(_rt.getp(l, "List.ids"), 0, k & 11)


@_rt.unchecked
def pys_rt_big_list(l: _rt.Ptr) -> int:
    # may l hold an item past 64 bits: its companion is the promoting ints' (BIGIDS, kind 3),
    # which only a program that opts in makes
    if not _rt.null(_rt.getp(l, "List.ids")) and _rt.word(_rt.getp(l, "List.ids"), 0) & 3 == 3 and pys_rt_opt_in() != 0:
        return 1
    return 0


# A list's identity companion (runtime.c's List comment has its layout): the words after its
# kind hold the items' boxes, which `is` and id() compare, made at the first observation. A raw
# store leaves its entry null and marks the companion pending (bit 2), without allocating;
# list_identity_slow then boxes what is missing. The promoting ints' companion (BIGIDS) holds
# the Mpz of each item past 64 bits instead: an identity observer upgrades it to integer boxes
# once. tools/check_lean_companion.py compares these functions, and the constructor, growth
# and slice copy, with its contracts, and tools/test_runtime_list_identity.py checks that a
# clean companion's get, set and append make no call.
@_rt.noinline
@_rt.unchecked
def list_identity_slow(l: _rt.Ptr, kind: int) -> None:
    pys_rt_opt_in()
    if pys_rt_big_list(l) != 0 and kind & 3 == 1:
        if _rt.get(l, "List.cap") == 0:
            _rt.setp(l, "List.ids", pys_rt_empty_identity(1))
            return
        i = 0
        while i < _rt.get(l, "List.len"):
            m = _rt.nil()
            if _rt.word(_rt.getp(l, "List.a"), i) == -9223372036854775807 - 1:
                m = _rt.ptr(_rt.word(_rt.getp(l, "List.ids"), i + 1))
            q = pys_dyn_big(_rt.word(_rt.getp(l, "List.a"), i) if _rt.null(m) else 0, m)
            _rt.put(_rt.getp(l, "List.ids"), i + 1, _rt.addr(q))
            i += 1
        _rt.put(_rt.getp(l, "List.ids"), 0, 1)
        return
    if _rt.null(_rt.getp(l, "List.ids")):
        # (where its size overflows, the allocator's fatal MemoryError)
        if _rt.get(l, "List.cap") > 1152921504606846974:
            pys_rt_oom()
        ids = pys_alloc((_rt.get(l, "List.cap") + 1) * 8)
        _rt.put(ids, 0, kind & 11)
        _rt.setp(l, "List.ids", ids)
    i = 0
    while i < _rt.get(l, "List.len"):
        if _rt.word(_rt.getp(l, "List.ids"), i + 1) == 0:
            box = pys_rt_list_box(_rt.word(_rt.getp(l, "List.a"), i), _rt.word(_rt.getp(l, "List.ids"), 0))
            _rt.put(_rt.getp(l, "List.ids"), i + 1, box)
        i += 1
    _rt.put(_rt.getp(l, "List.ids"), 0, _rt.word(_rt.getp(l, "List.ids"), 0) & 11)


@_rt.unchecked
def pys_list_identity(l: _rt.Ptr, kind: int) -> None:
    # (the clean test stays small enough for LLVM to inline into the getters and stores, in the
    # precompiled JIT runtime as in AOT: only a missing or pending companion calls out)
    if _rt.null(_rt.getp(l, "List.ids")) or _rt.word(_rt.getp(l, "List.ids"), 0) & 4 != 0 or (kind & 3 == 1 and pys_rt_big_list(l) != 0):
        list_identity_slow(l, kind)


@_rt.unchecked
def pys_list_get_identity(l: _rt.Ptr, i: int, kind: int) -> _rt.Ptr:
    n = _rt.get(l, "List.len")
    if i < 0:
        i += n
    if i < 0 or i >= n:
        raise IndexError("list index out of range")
    pys_list_identity(l, kind)
    return _rt.ptr(_rt.word(_rt.getp(l, "List.ids"), i + 1))


@_rt.unchecked
def pys_list_set_identity(l: _rt.Ptr, i: int, v: int, box: _rt.Ptr, kind: int) -> None:
    n = _rt.get(l, "List.len")
    if i < 0:
        i += n
    if i < 0 or i >= n:
        raise IndexError("list assignment index out of range")
    pys_list_identity(l, kind)
    _rt.put(_rt.getp(l, "List.ids"), i + 1, _rt.addr(box))
    _rt.put(_rt.getp(l, "List.a"), i, v)


@_rt.unchecked
def pys_list_append_identity(l: _rt.Ptr, v: int, box: _rt.Ptr, kind: int) -> None:
    pys_list_identity(l, kind)
    if _rt.get(l, "List.len") == _rt.get(l, "List.cap"):
        pys_list_reserve(l, _rt.get(l, "List.len") + 1)
    n = _rt.get(l, "List.len")
    _rt.put(_rt.getp(l, "List.ids"), n + 1, _rt.addr(box))
    _rt.put(_rt.getp(l, "List.a"), n, v)
    _rt.set(l, "List.len", n + 1)


@_rt.unchecked
def pys_rt_lbig(l: _rt.Ptr, i: int) -> _rt.Ptr:
    # the Mpz of item i where it is an int past 64 bits (its slot holds -2**63), else null: in
    # the companion of promoting ints, or in the box that an identity companion holds
    if _rt.word(_rt.getp(l, "List.a"), i) != -9223372036854775807 - 1 or _rt.null(_rt.getp(l, "List.ids")):
        return _rt.nil()
    if pys_rt_big_list(l) != 0:
        return _rt.ptr(_rt.word(_rt.getp(l, "List.ids"), i + 1))
    if _rt.word(_rt.getp(l, "List.ids"), 0) & 3 == 1 and _rt.word(_rt.getp(l, "List.ids"), i + 1) != 0 and pys_rt_opt_in() != 0:
        return pys_dyn_big_ptr(_rt.ptr(_rt.word(_rt.getp(l, "List.ids"), i + 1)))
    return _rt.nil()


@_rt.unchecked
def big_companion(l: _rt.Ptr) -> None:
    # the companion that the first int past 64 bits makes
    if _rt.null(_rt.getp(l, "List.ids")):
        if _rt.get(l, "List.cap") > 1152921504606846974:
            pys_rt_oom()
        ids = pys_alloc((_rt.get(l, "List.cap") + 1) * 8)
        _rt.put(ids, 0, 3)
        _rt.setp(l, "List.ids", ids)


@_rt.unchecked
def big_companion_item(l: _rt.Ptr, m: _rt.Ptr) -> int:
    # what the companion holds for Mpz m: the Mpz, or its box where the companion holds identities
    return _rt.addr(m) if pys_rt_big_list(l) != 0 else _rt.addr(pys_dyn_big(0, m))


@_rt.unchecked
def pys_list_set_big(l: _rt.Ptr, i: int, m: _rt.Ptr) -> None:
    n = _rt.get(l, "List.len")
    if i < 0:
        i += n
    if i < 0 or i >= n:
        raise IndexError("list assignment index out of range")
    big_companion(l)
    box = big_companion_item(l, m)
    _rt.put(_rt.getp(l, "List.ids"), i + 1, box)
    _rt.put(_rt.getp(l, "List.a"), i, -9223372036854775807 - 1)


@_rt.unchecked
def pys_list_append_big(l: _rt.Ptr, m: _rt.Ptr) -> None:
    big_companion(l)
    box = big_companion_item(l, m)
    if _rt.get(l, "List.len") == _rt.get(l, "List.cap"):
        pys_list_reserve(l, _rt.get(l, "List.len") + 1)
    n = _rt.get(l, "List.len")
    _rt.put(_rt.getp(l, "List.ids"), n + 1, box)
    _rt.set(l, "List.len", n + 1)
    _rt.put(_rt.getp(l, "List.a"), n, -9223372036854775807 - 1)


@_rt.unchecked
def pys_list_insert_big(l: _rt.Ptr, i: int, m: _rt.Ptr) -> None:
    if i < 0:
        i += _rt.get(l, "List.len")
        if i < 0:
            i = 0
    if i > _rt.get(l, "List.len"):
        i = _rt.get(l, "List.len")
    big_companion(l)
    box = big_companion_item(l, m)
    pys_list_reserve(l, _rt.get(l, "List.len") + 1)
    ids = _rt.getp(l, "List.ids")
    _rt.move(_rt.at(ids, i + 2), _rt.at(ids, i + 1), (_rt.get(l, "List.len") - i) * 8)
    _rt.put(ids, i + 1, box)
    a = _rt.getp(l, "List.a")
    _rt.move(_rt.at(a, i + 1), _rt.at(a, i), (_rt.get(l, "List.len") - i) * 8)
    _rt.put(a, i, -9223372036854775807 - 1)
    _rt.set(l, "List.len", _rt.get(l, "List.len") + 1)


@_rt.unchecked
def pys_list_big_at(l: _rt.Ptr, i: int) -> _rt.Ptr:
    # the Mpz of the item at index i (as pys_list_get takes it) whose slot holds -2**63, or null
    if i < 0:
        i += _rt.get(l, "List.len")
    return pys_rt_lbig(l, i)


# ---- searches. A list of ints or bools that has no companion (so no item past 64 bits and no
# identity boxes), and a list of strs, compare slots as runtime.c's eqitem does for the
# descriptors "i", "b" and "s", without its walk of the descriptor for each item: 1 where the
# slots' values decide, 2 where pys_str_eq does (a null slot, None, equals only None). No code of
# the program's runs in these comparisons, so the list cannot change under the search. Any other
# list compares through pys_rt_list_item_eq, which may run an __eq__: the length is read again
# for each item.


@_rt.unchecked
def scalar_items(l: _rt.Ptr, d: str) -> int:
    if _rt.byte_at(str_bytes(d), 1) != 0 or not _rt.null(_rt.getp(l, "List.ids")):
        return 0
    c = _rt.byte_at(str_bytes(d), 0)
    return 1 if c == 105 or c == 98 else 2 if c == 115 else 0


@_rt.unchecked
def str_item_eq(a: int, b: int) -> bool:
    if a != 0 and b != 0:
        return pys_str_eq(_rt.as_str(_rt.ptr(a)), _rt.as_str(_rt.ptr(b))) != 0
    return a == b


@_rt.unchecked
def index_in(l: _rt.Ptr, v: int, d: str, st: int, en: int) -> int:
    # the first i in [st, en) where l[i] == v, or -1
    if st < 0:
        st += _rt.get(l, "List.len")
        if st < 0:
            st = 0
    if en < 0:
        en += _rt.get(l, "List.len")
        if en < 0:
            en = 0
    k = scalar_items(l, d)
    if k != 0:
        e = en if en < _rt.get(l, "List.len") else _rt.get(l, "List.len")
        a = _rt.getp(l, "List.a")
        j = st
        if k == 1:
            while j < e:
                if _rt.word(a, j) == v:
                    return j
                j += 1
            return -1
        while j < e:
            if str_item_eq(_rt.word(a, j), v):
                return j
            j += 1
        return -1
    j = st
    while j < en and j < _rt.get(l, "List.len"):
        if pys_rt_list_item_eq(l, j, v, d) != 0:
            return j
        j += 1
    return -1


@_rt.unchecked
def pys_list_find(l: _rt.Ptr, v: int, d: str) -> int:
    # x in l: x's first index, or -1
    k = scalar_items(l, d)
    if k != 0:
        n = _rt.get(l, "List.len")
        a = _rt.getp(l, "List.a")
        i = 0
        if k == 1:
            while i < n:
                if _rt.word(a, i) == v:
                    return i
                i += 1
            return -1
        while i < n:
            if str_item_eq(_rt.word(a, i), v):
                return i
            i += 1
        return -1
    i = 0
    while i < _rt.get(l, "List.len"):
        if pys_rt_list_item_eq(l, i, v, d) != 0:
            return i
        i += 1
    return -1


def pys_list_index(l: _rt.Ptr, v: int, d: str, st: int, en: int) -> int:
    # list.index(v, start, stop)
    i = index_in(l, v, d, st, en)
    if i < 0:
        pys_rt_not_in_list(v, d)
    return i


def pys_list_index_as(l: _rt.Ptr, v: int, d: str, st: int, en: int, ok: int, x: int, xd: str) -> int:
    # list.index(x, start, stop) of a number x of another type than the items: v is the item
    # equal to x, if there is one (ok)
    i = index_in(l, v, d, st, en) if ok != 0 else -1
    if i < 0:
        pys_rt_not_in_list(x, xd)
    return i


@_rt.unchecked
def pys_list_count(l: _rt.Ptr, v: int, d: str) -> int:
    c = 0
    k = scalar_items(l, d)
    if k != 0:
        n = _rt.get(l, "List.len")
        a = _rt.getp(l, "List.a")
        i = 0
        if k == 1:
            while i < n:
                c += 1 if _rt.word(a, i) == v else 0
                i += 1
            return c
        while i < n:
            c += 1 if str_item_eq(_rt.word(a, i), v) else 0
            i += 1
        return c
    i = 0
    while i < _rt.get(l, "List.len"):
        c += pys_rt_list_item_eq(l, i, v, d)
        i += 1
    return c


@_rt.unchecked
def pys_list_remove(l: _rt.Ptr, v: int, d: str) -> None:
    i = pys_list_find(l, v, d)
    if i < 0:
        raise ValueError("list.remove(x): x not in list")
    if i < _rt.get(l, "List.len"):  # (an __eq__ that shrank the list past i: CPython deletes nothing)
        pys_list_del(l, i)


# ---- min() and max(), and the searches, pops and inserts of an identity companion (its
# materialization, gets, sets and appends are with the companions' code above)


def pys_list_narrow(l: _rt.Ptr) -> None: ...


@_rt.unchecked
def pys_list_minmax(l: _rt.Ptr, d: str, mx: int) -> int:
    # min(l) or max(l): keeps the item it compared, whatever the comparison did to l
    if _rt.get(l, "List.len") == 0:
        if mx != 0:
            raise ValueError("max() iterable argument is empty")
        raise ValueError("min() iterable argument is empty")
    pys_list_narrow(l)
    op = 2 if mx != 0 else 0  # item > max, item < min
    m = _rt.word(_rt.getp(l, "List.a"), 0)
    i = 1
    while i < _rt.get(l, "List.len"):
        v = _rt.word(_rt.getp(l, "List.a"), i)
        if opv(v, m, str_bytes(d), op):
            m = v
        i += 1
    return m


@_rt.unchecked
def pys_list_big_minmax(l: _rt.Ptr, mx: int) -> tuple[int, _rt.Ptr]:
    # min(l) or max(l) of a list of ints, as a promoting int: the first of equal ones
    if _rt.get(l, "List.len") == 0:
        if mx != 0:
            raise ValueError("max() iterable argument is empty")
        raise ValueError("min() iterable argument is empty")
    hi = pys_rt_lbig(l, 0)
    lo = _rt.word(_rt.getp(l, "List.a"), 0) if _rt.null(hi) else 0
    i = 1
    while i < _rt.get(l, "List.len"):
        vh = pys_rt_lbig(l, i)
        vl = _rt.word(_rt.getp(l, "List.a"), i) if _rt.null(vh) else 0
        c = sign(vl, lo) if _rt.null(vh) and _rt.null(hi) else pys_big_cmp(vl, vh, lo, hi)
        if (c > 0) if mx != 0 else (c < 0):
            lo = vl
            hi = vh
        i += 1
    return lo, hi


@_rt.unchecked
def pys_list_minmax_identity(l: _rt.Ptr, d: str, mx: int, kind: int) -> _rt.Ptr:
    # min(l) or max(l) of a list of numbers with identities: the box of the item chosen
    if _rt.get(l, "List.len") == 0:
        if mx != 0:
            raise ValueError("max() iterable argument is empty")
        raise ValueError("min() iterable argument is empty")
    pys_list_identity(l, kind)
    at = 0
    i = 1
    while i < _rt.get(l, "List.len"):
        m = pys_rt_lbig(l, i)
        n = pys_rt_lbig(l, at)
        if not _rt.null(m) or not _rt.null(n):
            a = _rt.getp(l, "List.a")
            c = pys_big_cmp(0 if not _rt.null(m) else _rt.word(a, i), m, 0 if not _rt.null(n) else _rt.word(a, at), n)
            if (c > 0) if mx != 0 else (c < 0):
                at = i
        elif opv(_rt.word(_rt.getp(l, "List.a"), i), _rt.word(_rt.getp(l, "List.a"), at), str_bytes(d), 2 if mx != 0 else 0):
            at = i
        i += 1
    return _rt.ptr(_rt.word(_rt.getp(l, "List.ids"), at + 1))


@_rt.unchecked
def pys_list_find_pair(l: _rt.Ptr, v: int, d: str, vd: str) -> int:
    # x in l where x (descriptor vd) and the items (d) have different types
    i = 0
    while i < _rt.get(l, "List.len"):
        m = pys_rt_lbig(l, i)
        if big_eq(m, v, str_bytes(vd)) if not _rt.null(m) else eqpair_walk(_rt.word(_rt.getp(l, "List.a"), i), v, str_bytes(d), str_bytes(vd), 0):
            return i
        i += 1
    return -1


@_rt.unchecked
def pys_list_big_pop(l: _rt.Ptr, i: int) -> tuple[int, _rt.Ptr]:
    # l.pop(i) of a list of ints, as a promoting int
    if _rt.get(l, "List.len") == 0:
        raise IndexError("pop from empty list")
    n = _rt.get(l, "List.len")
    if i < 0:
        i += n
    if i < 0 or i >= n:
        raise IndexError("pop index out of range")
    m = pys_rt_lbig(l, i)
    v = _rt.word(_rt.getp(l, "List.a"), i) if _rt.null(m) else 0
    pys_list_pop(l, i)
    return v, m


@_rt.unchecked
def big_item_is(l: _rt.Ptr, i: int, lo: int, hi: _rt.Ptr, isf: int) -> bool:
    # item i of a list of ints == the promoting int {lo, hi}, or, where isf, the float of bits lo
    m = pys_rt_lbig(l, i)
    if isf != 0:
        if not _rt.null(m):
            return pys_big_cmp_float(0, m, _rt.bits_float(lo)) == 0
        return pys_cmp_if(_rt.word(_rt.getp(l, "List.a"), i), _rt.bits_float(lo)) == 0
    if not _rt.null(m) or not _rt.null(hi):
        return not _rt.null(m) and not _rt.null(hi) and pys_mpz_cmp(m, hi) == 0
    return _rt.word(_rt.getp(l, "List.a"), i) == lo


@_rt.unchecked
def pys_list_big_find(l: _rt.Ptr, lo: int, hi: _rt.Ptr, isf: int, op: int, st: int, en: int) -> int:
    # x in l (op 0: x's first index, or -1), l.count(x) (1), l.index(x, st, en) (2) and
    # l.remove(x) (3) of a list of ints l in a program that opts in to promoting ints, where x is
    # a promoting int ({lo, hi}) or, where isf, a float (of bits lo), which an int past 64 bits
    # may equal: exactly
    if op != 2:
        st = 0
        en = 9223372036854775807
    if st < 0:
        st += _rt.get(l, "List.len")
        if st < 0:
            st = 0
    if en < 0:
        en += _rt.get(l, "List.len")
        if en < 0:
            en = 0
    c = 0
    i = st
    while i < en and i < _rt.get(l, "List.len"):
        if big_item_is(l, i, lo, hi, isf):
            if op == 1:
                c += 1
            else:
                if op == 3:
                    pys_list_del(l, i)
                return i
        i += 1
    if op == 1:
        return c
    if op == 3:
        raise ValueError("list.remove(x): x not in list")
    if op == 2:
        s = pys_str_float(_rt.bits_float(lo)) if isf != 0 else pys_big_str(lo, hi)
        raise ValueError(s + " is not in list")
    return -1


@_rt.unchecked
def list_query_eq(l: _rt.Ptr, i: int, v: int, q: _rt.Ptr, d: _rt.Ptr, vd: _rt.Ptr) -> bool:
    # item i == the query v, whose box is q. A numeric query keeps its identity as well as its
    # raw value, which NaNs make observable in membership, count/index/remove and sequence
    # comparison
    if _rt.byte_at(vd, 0) == ord("A"):  # (__eq__ may have made a raw store at the next index)
        pys_list_identity(l, _rt.word(_rt.getp(l, "List.ids"), 0))
    item = _rt.ptr(_rt.word(_rt.getp(l, "List.ids"), i + 1))
    if _rt.addr(item) == _rt.addr(q):
        return True
    if _rt.byte_at(vd, 0) == ord("A"):  # (the original query may be wide or run __eq__)
        return pys_dyn_eq(item, q) != 0
    m = pys_rt_lbig(l, i)
    if not _rt.null(m):
        return big_eq(m, v, vd)
    return eqpair_walk(_rt.word(_rt.getp(l, "List.a"), i), v, d, vd, 0)


@_rt.unchecked
def pys_list_find_identity(l: _rt.Ptr, v: int, q: _rt.Ptr, d: str, vd: str, kind: int) -> int:
    pys_list_identity(l, kind)
    i = 0
    while i < _rt.get(l, "List.len"):
        if list_query_eq(l, i, v, q, str_bytes(d), str_bytes(vd)):
            return i
        i += 1
    return -1


@_rt.unchecked
def pys_list_index_identity(l: _rt.Ptr, v: int, q: _rt.Ptr, d: str, vd: str, kind: int, st: int, en: int) -> int:
    pys_list_identity(l, kind)
    if st < 0:
        st += _rt.get(l, "List.len")
        if st < 0:
            st = 0
    if en < 0:
        en += _rt.get(l, "List.len")
        if en < 0:
            en = 0
    i = st
    while i < en and i < _rt.get(l, "List.len"):
        if list_query_eq(l, i, v, q, str_bytes(d), str_bytes(vd)):
            return i
        i += 1
    pys_rt_not_in_list(v, vd)
    return -1  # (not reached)


@_rt.unchecked
def pys_list_count_identity(l: _rt.Ptr, v: int, q: _rt.Ptr, d: str, vd: str, kind: int) -> int:
    pys_list_identity(l, kind)
    n = 0
    i = 0
    while i < _rt.get(l, "List.len"):
        n += 1 if list_query_eq(l, i, v, q, str_bytes(d), str_bytes(vd)) else 0
        i += 1
    return n


@_rt.unchecked
def pys_list_remove_identity(l: _rt.Ptr, v: int, q: _rt.Ptr, d: str, vd: str, kind: int) -> None:
    i = pys_list_find_identity(l, v, q, d, vd, kind)
    if i < 0:
        raise ValueError("list.remove(x): x not in list")
    if i < _rt.get(l, "List.len"):
        pys_list_del(l, i)


@_rt.unchecked
def pys_list_pop_identity(l: _rt.Ptr, i: int, kind: int) -> _rt.Ptr:
    # l.pop(i) of a list of numbers with identities: the item's box
    if _rt.get(l, "List.len") == 0:
        raise IndexError("pop from empty list")
    n = _rt.get(l, "List.len")
    if i < 0:
        i += n
    if i < 0 or i >= n:
        raise IndexError("pop index out of range")
    pys_list_identity(l, kind)
    q = _rt.ptr(_rt.word(_rt.getp(l, "List.ids"), i + 1))
    pys_list_pop(l, i)
    return q


@_rt.unchecked
def pys_list_insert_identity(l: _rt.Ptr, i: int, v: int, q: _rt.Ptr, kind: int) -> None:
    # l.insert(i, v) of a list of numbers with identities, v's box q
    if i < 0:
        i += _rt.get(l, "List.len")
        if i < 0:
            i = 0
    if i > _rt.get(l, "List.len"):
        i = _rt.get(l, "List.len")
    pys_list_identity(l, kind)
    pys_list_reserve(l, _rt.get(l, "List.len") + 1)
    n = _rt.get(l, "List.len")
    ids = _rt.getp(l, "List.ids")
    _rt.move(_rt.at(ids, i + 2), _rt.at(ids, i + 1), (n - i) * 8)
    _rt.put(ids, i + 1, _rt.addr(q))
    a = _rt.getp(l, "List.a")
    _rt.move(_rt.at(a, i + 1), _rt.at(a, i), (n - i) * 8)
    _rt.put(a, i, v)
    _rt.set(l, "List.len", n + 1)


@_rt.unchecked
def pys_m_ufloats(l: _rt.Ptr, d: str) -> _rt.Ptr:
    # math.fsum()'s floats of a list of a union's numbers (d the union's)
    r = pys_list_new_atomic(_rt.get(l, "List.len"))
    out = _rt.words(2)
    i = 0
    while i < _rt.get(l, "List.len"):
        e = eq_resolve(_rt.word(_rt.getp(l, "List.a"), i), str_bytes(d), out)
        x = _rt.word(out, 0)
        _rt.put(_rt.getp(r, "List.a"), i, x if _rt.byte_at(e, 0) == ord("f") else _rt.float_bits(float(x)))
        i += 1
    _rt.set(r, "List.len", _rt.get(l, "List.len"))
    return r


# ---- counted tuples (runtime.c's VTuple): a tuple[X, ...], its items after its header. Its
# copies own their identity companions but share the items' boxes, which are immutable once
# made: a pending numeric item's is made before it is shared


def pys_box(v: int) -> _rt.Ptr: ...


@_rt.unchecked
def vtuple_ids(t: _rt.Ptr, kind: int) -> None:
    # t's identity companion, made where it has none
    pys_rt_opt_in()
    if _rt.null(_rt.getp(t, "VTuple.ids")):
        if _rt.get(t, "VTuple.len") > 1152921504606846974:
            pys_rt_oom()
        ids = pys_alloc((_rt.get(t, "VTuple.len") + 1) * 8)
        _rt.put(ids, 0, kind)
        _rt.setp(t, "VTuple.ids", ids)


@_rt.unchecked
def vtuple_identity(t: _rt.Ptr) -> None:
    # the boxes of t's pending items
    if not _rt.null(_rt.getp(t, "VTuple.ids")) and pys_rt_opt_in() != 0:
        ids = _rt.getp(t, "VTuple.ids")
        for i in range(_rt.get(t, "VTuple.len")):
            if _rt.word(ids, i + 1) == 0:
                _rt.put(ids, i + 1, pys_rt_list_box(_rt.word(vtuple_items(t), i), _rt.word(ids, 0)))


@_rt.unchecked
def pys_vtuple_set_identity(t: _rt.Ptr, index: int, box: _rt.Ptr, kind: int) -> None:
    vtuple_ids(t, kind)
    _rt.put(_rt.getp(t, "VTuple.ids"), index + 1, _rt.addr(box))


@_rt.unchecked
def pys_vtuple_get_identity(t: _rt.Ptr, index: int, kind: int) -> _rt.Ptr:
    if _rt.null(t):
        raise TypeError("'NoneType' object is not subscriptable")
    n = _rt.get(t, "VTuple.len")
    if index < 0:
        index += n
    if index < 0 or index >= n:
        raise IndexError("tuple index out of range")
    vtuple_ids(t, kind)
    if _rt.word(_rt.getp(t, "VTuple.ids"), index + 1) == 0:
        box = pys_rt_list_box(_rt.word(vtuple_items(t), index), kind)
        _rt.put(_rt.getp(t, "VTuple.ids"), index + 1, box)
    return _rt.ptr(_rt.word(_rt.getp(t, "VTuple.ids"), index + 1))


@_rt.unchecked
def pys_vtuple_from(src: _rt.Ptr, count: int) -> _rt.Ptr:
    # a tuple of count items copied from src: they are its own, which a later change to the list
    # that held them does not reach. A scanned allocation keeps pointer items and boxes alive
    if count < 0 or count > _rt.udiv(9223372036854775807 - _rt.sizeof("VTuple"), 8):
        raise MemoryError
    if count != 0 and _rt.null(src):
        raise TypeError("'NoneType' object is not iterable")
    t = pys_alloc(_rt.sizeof("VTuple") + count * 8)
    _rt.set(t, "VTuple.len", count)
    if count != 0:
        _rt.cpy(vtuple_items(t), src, count * 8)
    return t


@_rt.unchecked
def pys_vtuple_new(src: _rt.Ptr) -> _rt.Ptr:
    # tuple(l)
    if _rt.null(src):
        raise TypeError("'NoneType' object is not iterable")
    pys_list_narrow(src)  # (a tuple[int, ...] holds 64-bit ints: BIGIDS)
    t = pys_vtuple_from(_rt.getp(src, "List.a"), _rt.get(src, "List.len"))
    if not _rt.null(_rt.getp(src, "List.ids")) and pys_rt_big_list(src) == 0 and pys_rt_opt_in() != 0:
        pys_list_identity(src, _rt.word(_rt.getp(src, "List.ids"), 0))
        vtuple_ids(t, _rt.word(_rt.getp(src, "List.ids"), 0))
        _rt.cpy(_rt.at(_rt.getp(t, "VTuple.ids"), 1), _rt.at(_rt.getp(src, "List.ids"), 1), _rt.get(src, "List.len") * 8)
    return t


@_rt.unchecked
def pys_vtuple_box(src: _rt.Ptr) -> _rt.Ptr:
    # the immutable widening of a tuple of ints, floats or bools to one of X | None: a box of each
    if _rt.null(src):
        raise TypeError("'NoneType' object is not iterable")
    t = pys_vtuple_from(vtuple_items(src), _rt.get(src, "VTuple.len"))
    for i in range(_rt.get(src, "VTuple.len")):
        _rt.put(vtuple_items(t), i, _rt.addr(pys_box(_rt.word(vtuple_items(src), i))))
    if not _rt.null(_rt.getp(src, "VTuple.ids")) and pys_rt_opt_in() != 0:
        vtuple_identity(src)
        vtuple_ids(t, _rt.word(_rt.getp(src, "VTuple.ids"), 0) | 8)
        _rt.cpy(_rt.at(_rt.getp(t, "VTuple.ids"), 1), _rt.at(_rt.getp(src, "VTuple.ids"), 1), _rt.get(src, "VTuple.len") * 8)
    return t


@_rt.unchecked
def pys_vtuple_get(t: _rt.Ptr, index: int) -> int:
    if _rt.null(t):
        raise TypeError("'NoneType' object is not subscriptable")
    n = _rt.get(t, "VTuple.len")
    if index < 0:
        index += n
    if index < 0 or index >= n:
        raise IndexError("tuple index out of range")
    return _rt.word(vtuple_items(t), index)


@_rt.unchecked
def pys_vtuple_concat(a: _rt.Ptr, b: _rt.Ptr) -> _rt.Ptr:
    # a + b: a new tuple of the items of both, or the other operand itself where one is empty, as
    # CPython's tupleconcat gives it
    na = _rt.get(a, "VTuple.len")
    nb = _rt.get(b, "VTuple.len")
    if na == 0:
        return b
    if nb == 0:
        return a
    if na > _rt.udiv(9223372036854775807 - _rt.sizeof("VTuple"), 8) - nb:
        raise MemoryError
    t = pys_alloc(_rt.sizeof("VTuple") + (na + nb) * 8)
    _rt.set(t, "VTuple.len", na + nb)
    _rt.cpy(vtuple_items(t), vtuple_items(a), na * 8)
    _rt.cpy(_rt.at(vtuple_items(t), na), vtuple_items(b), nb * 8)
    if (not _rt.null(_rt.getp(a, "VTuple.ids")) or not _rt.null(_rt.getp(b, "VTuple.ids"))) and pys_rt_opt_in() != 0:
        kind = _rt.word(_rt.getp(a, "VTuple.ids"), 0) if not _rt.null(_rt.getp(a, "VTuple.ids")) else _rt.word(_rt.getp(b, "VTuple.ids"), 0)
        vtuple_ids(a, kind)
        vtuple_ids(b, kind)
        vtuple_identity(a)
        vtuple_identity(b)
        vtuple_ids(t, kind)
        _rt.cpy(_rt.at(_rt.getp(t, "VTuple.ids"), 1), _rt.at(_rt.getp(a, "VTuple.ids"), 1), na * 8)
        _rt.cpy(_rt.at(_rt.getp(t, "VTuple.ids"), na + 1), _rt.at(_rt.getp(b, "VTuple.ids"), 1), nb * 8)
    return t


@_rt.unchecked
def pys_vtuple_slice(t: _rt.Ptr, lo: int, hi: int, st: int) -> _rt.Ptr:
    # t[lo:hi:st]; all of t is t itself, as in CPython
    st = slice_step(st)
    lo = slice_lo(lo, st, _rt.get(t, "VTuple.len"))
    n = slice_count(lo, hi, st, _rt.get(t, "VTuple.len"))
    if st == 1 and n == _rt.get(t, "VTuple.len"):
        return t
    r = pys_alloc(_rt.sizeof("VTuple") + n * 8)
    _rt.set(r, "VTuple.len", n)
    for i in range(n):
        _rt.put(vtuple_items(r), i, _rt.word(vtuple_items(t), lo + i * st))
    if not _rt.null(_rt.getp(t, "VTuple.ids")) and pys_rt_opt_in() != 0:
        vtuple_identity(t)
        vtuple_ids(r, _rt.word(_rt.getp(t, "VTuple.ids"), 0))
        for i in range(n):
            _rt.put(_rt.getp(r, "VTuple.ids"), i + 1, _rt.word(_rt.getp(t, "VTuple.ids"), lo + i * st + 1))
    return r


@_rt.unchecked
def pys_vtuple_index(t: _rt.Ptr, v: int, d: str, st: int, en: int) -> int:
    # tuple.index(v, start, stop), as tuple_index_impl
    if st < 0:
        st += _rt.get(t, "VTuple.len")
        if st < 0:
            st = 0
    if en < 0:
        en += _rt.get(t, "VTuple.len")
    j = st
    while j < en and j < _rt.get(t, "VTuple.len"):
        if eqitem(_rt.word(vtuple_items(t), j), v, str_bytes(d)):
            return j
        j += 1
    raise ValueError("tuple.index(x): x not in tuple")


@_rt.unchecked
def pys_vtuple_count(t: _rt.Ptr, v: int, d: str) -> int:
    c = 0
    for i in range(_rt.get(t, "VTuple.len")):
        c += 1 if eqitem(_rt.word(vtuple_items(t), i), v, str_bytes(d)) else 0
    return c


@_rt.unchecked
def pys_vtuple_list(t: _rt.Ptr) -> _rt.Ptr:
    # list(t)
    if _rt.null(t):
        raise TypeError("'NoneType' object is not iterable")
    n = _rt.get(t, "VTuple.len")
    l = pys_list_new(n)
    if n != 0:
        _rt.cpy(_rt.getp(l, "List.a"), vtuple_items(t), n * 8)
    _rt.set(l, "List.len", n)
    if not _rt.null(_rt.getp(t, "VTuple.ids")) and pys_rt_opt_in() != 0:
        vtuple_identity(t)
        if _rt.get(l, "List.cap") > 1152921504606846974:
            pys_rt_oom()
        ids = pys_alloc((_rt.get(l, "List.cap") + 1) * 8)
        _rt.cpy(ids, _rt.getp(t, "VTuple.ids"), (n + 1) * 8)
        _rt.setp(l, "List.ids", ids)
    return l


# ---- list.sort(): CPython 3.13's timsort (Objects/listobject.c, designed in listsort.txt), ported
# function by function so that it makes exactly CPython's sequence of `<` comparisons, which is
# observable (where NaNs end up, what an __lt__ with side effects sees): each ISLT(x, y) there is
# one islt(x, y) here, in the same order. Portions derived from CPython's Objects/listobject.c:
# Copyright (c) 2001-2024 Python Software Foundation; All Rights Reserved; used under the PSF
# License Agreement (see THIRD_PARTY_NOTICES).
# Natural runs, extended to minrun items by binary insertion, are merged as the powersort policy
# decides; a merge copies the shorter run to a buffer and gallops while one side keeps winning.
# key= sorts records of the keys and the items (pys_list_keyed). As in CPython, the list looks
# empty while it is sorted (its items are the sentinel's), and growing it from __lt__ makes the
# sort fail afterwards. Items can exist only in the merge buffer while a comparison runs the
# collector: the buffer's address is a word of the sort's state in its frame, which merge_at,
# a call of its own, keeps in memory. A comparison that raises into a try leaves the list with
# all its items, in the order reached, as in CPython: an unwind action (pys_rt_sort_undo, whose
# record sort_guard makes) copies back the items that are only in the buffer, from where the
# merge noted them last (sort_note, before each comparison that may raise), undoes reverse='s
# reversal and gives the list its array back. The record is on the heap, so that the action can
# run when the sort's frame is gone, and the merges find it in a static (keep_u). The merges that
# note are separate copies (keep), which only a program with try or with calls: one without them
# keeps its sort, and makes no record.
# The sort's state is words in its frame: 0 the merge buffer, 1 its size, 2 min_gallop, 3 the
# pending runs, 4 the items; from 5, each run's start, length and powersort power. Item kinds
# whose comparison is inline: 1 int or bool, 2 float, 3 str, 4 object; 0 any other (opv).


# What it takes from runtime.c: whether the program has try or with (pys_rt_eh), and the stack of
# unwind actions that a raise into a try runs, the latest first (pys_unwind_push, which a frame
# left another way forgets: pys_unwind_pop)
def pys_rt_eh() -> int: ...
def pys_unwind_push(fn: _rt.Ptr, arg: _rt.Ptr) -> None: ...
def pys_unwind_pop() -> None: ...


# The sentinel that a list's items are while it is sorted: a static word, whose address only matters
@_rt.inline
def sorting() -> _rt.Ptr:
    return _rt.static("sorting", 1)


# The Undo record of the sort running, null if it needs none (keep_u: a comparison may sort another
# list), set only in a program with try or with. Its words: 0 the list, 1 its item array, 2 its
# length, 3 its capacity, 4 reverse=; 5 where the items noted go back, 6 where they are, 7 their
# count (0: every item is in the array); 8 the Undo of the sort it runs in. The static is not
# scanned: the sort's frame, then the unwind action, holds the record
@_rt.inline
def keep_u() -> _rt.Ptr:
    return _rt.ptr(_rt.word(_rt.static("keep_u", 1), 0))


@_rt.inline
def set_keep_u(u: _rt.Ptr) -> None:
    _rt.put(_rt.static("keep_u", 1), 0, _rt.addr(u))


def sort_guard(l: _rt.Ptr, a: _rt.Ptr, n: int, cap: int, rev: int) -> _rt.Ptr:
    # the Undo of a sort whose comparisons may raise into a try, with its unwind action
    u = pys_alloc(72)
    _rt.put(u, 0, _rt.addr(l))
    _rt.put(u, 1, _rt.addr(a))
    _rt.put(u, 2, n)
    _rt.put(u, 3, cap)
    _rt.put(u, 4, rev)
    _rt.put(u, 7, 0)
    _rt.put(u, 8, _rt.addr(keep_u()))
    pys_unwind_push(_rt.fn("pys_rt_sort_undo"), u)
    return u


@_rt.unchecked
def pys_rt_sort_undo(u: _rt.Ptr) -> None:
    # the unwind action of a sort whose comparison raised into a try (sort_guard). It does not raise
    n = _rt.word(u, 2)
    a = _rt.ptr(_rt.word(u, 1))
    if _rt.word(u, 7) != 0:
        _rt.cpy(_rt.ptr(_rt.word(u, 5)), _rt.ptr(_rt.word(u, 6)), _rt.word(u, 7) * 8)
    if _rt.word(u, 4) != 0:
        rev_words(a, n)
    l = _rt.ptr(_rt.word(u, 0))
    _rt.set(l, "List.len", n)
    _rt.set(l, "List.cap", _rt.word(u, 3))
    _rt.setp(l, "List.a", a)
    _rt.put(_rt.static("keep_u", 1), 0, _rt.word(u, 8))


@_rt.inline
def sort_note(dst: _rt.Ptr, src: _rt.Ptr, k: int) -> None:
    # before a comparison that may raise: the k items at src, which belong at dst, are in the
    # merge buffer alone
    u = keep_u()
    _rt.put(u, 5, _rt.addr(dst))
    _rt.put(u, 6, _rt.addr(src))
    _rt.put(u, 7, k)


@_rt.inline
@_rt.unchecked
def islt(kind: int, d: _rt.Ptr, cls: int, x: int, y: int) -> bool:
    # ISLT: opv(x, y, d, 0), its common cases inline
    if kind == 1:
        return x < y
    if kind == 2:
        return _rt.bits_float(x) < _rt.bits_float(y)
    if kind == 3:
        return pys_str_cmp(_rt.as_str(_rt.ptr(x)), _rt.as_str(_rt.ptr(y))) < 0
    if kind == 4:
        return pys_obj_cmp(cls, 0, x, y) != 0
    return opv(x, y, d, 0)


@_rt.unchecked
def binarysort(kind: int, d: _rt.Ptr, cls: int, a: _rt.Ptr, n: int, ok: int) -> None:
    # a[:ok] is sorted: binary insertion of the rest. Random data makes the comparison's branch
    # unpredictable: each step is a select
    if ok == 0:
        ok = 1
    while ok < n:
        lo = 0
        hi = ok
        x = _rt.word(a, ok)
        while True:
            m = (lo + hi) >> 1
            c = islt(kind, d, cls, x, _rt.word(a, m))
            hi = m if c else hi
            lo = lo if c else m + 1
            if lo >= hi:
                break
        _rt.move(_rt.at(a, lo + 1), _rt.at(a, lo), (ok - lo) * 8)
        _rt.put(a, lo, x)
        ok += 1


@_rt.unchecked
def count_run(kind: int, d: _rt.Ptr, cls: int, a: _rt.Ptr, n: int) -> int:
    # the length of the run that starts a[:n], made ascending
    k = 1
    neq = 0
    while k < n and not islt(kind, d, cls, _rt.word(a, k), _rt.word(a, k - 1)):
        k += 1
    if k == n:
        return k
    if k > 1:
        if islt(kind, d, cls, _rt.word(a, 0), _rt.word(a, k - 1)):
            return k
        rev_words(a, k)  # (all equal so far: descending)
    k += 1
    while k < n:
        # descending: stretches of equal items are reversed on the way, so that the final
        # reversal keeps them in order
        if islt(kind, d, cls, _rt.word(a, k), _rt.word(a, k - 1)):
            rev_words(_rt.at(a, k - neq - 1), neq + 1)
            neq = 0
        elif islt(kind, d, cls, _rt.word(a, k - 1), _rt.word(a, k)):
            break
        else:
            neq += 1
        k += 1
    rev_words(_rt.at(a, k - neq - 1), neq + 1)
    rev_words(a, k)
    while k < n and not islt(kind, d, cls, _rt.word(a, k), _rt.word(a, k - 1)):
        k += 1  # (reversed, it may go on ascending)
    return k


@_rt.inline
@_rt.unchecked
def goes_before(kind: int, d: _rt.Ptr, cls: int, key: int, x: int, right: bool) -> bool:
    # gallop's PRE(x): x < key for gallop_left, not key < x for gallop_right
    if right:
        return not islt(kind, d, cls, key, x)
    return islt(kind, d, cls, x, key)


@_rt.unchecked
def gallop(kind: int, d: _rt.Ptr, cls: int, key: int, a: _rt.Ptr, n: int, hint: int, right: bool) -> int:
    # gallop_left (right False) and gallop_right (True): where key goes in the sorted a[:n],
    # searching outwards from a[hint]; the k with a[k-1] < key <= a[k], or a[k-1] <= key < a[k]
    ofs = 1
    last = 0
    if goes_before(kind, d, cls, key, _rt.word(a, hint), right):
        # right, until a[hint + ofs] does not go before key
        mx = n - hint
        while ofs < mx and goes_before(kind, d, cls, key, _rt.word(a, hint + ofs), right):
            last = ofs
            ofs = (ofs << 1) + 1
        if ofs > mx:
            ofs = mx
        last += hint
        ofs += hint
    else:
        # left, until a[hint - ofs] goes before key
        mx = hint + 1
        while ofs < mx and not goes_before(kind, d, cls, key, _rt.word(a, hint - ofs), right):
            last = ofs
            ofs = (ofs << 1) + 1
        if ofs > mx:
            ofs = mx
        k = last
        last = hint - ofs
        ofs = hint - k
    last += 1
    while last < ofs:
        m = last + ((ofs - last) >> 1)
        if goes_before(kind, d, cls, key, _rt.word(a, m), right):
            last = m + 1
        else:
            ofs = m
    return ofs


@_rt.unchecked
def getmem(ms: _rt.Ptr, kind: int, need: int) -> _rt.Ptr:
    # merge_getmem, growing geometrically (ints and floats: nothing in it to scan)
    if need > _rt.word(ms, 1):
        nt = need if need > 2 * _rt.word(ms, 1) else 2 * _rt.word(ms, 1)
        _rt.put(ms, 1, nt)
        t = pys_alloc_atomic(nt * 8) if kind == 1 or kind == 2 else pys_alloc(nt * 8)
        _rt.put(ms, 0, _rt.addr(t))
    return _rt.ptr(_rt.word(ms, 0))


@_rt.inline
@_rt.unchecked
def merge_lo(ms: _rt.Ptr, kind: int, d: _rt.Ptr, cls: int, a: _rt.Ptr, na: int, nb: int, keep: bool) -> None:
    # na <= nb: run a goes to the buffer, and the merge fills a[:na + nb] from the left. a's
    # items are at t[pi:], b's at a[bi:], the next slot is a[di]
    t = getmem(ms, kind, na)
    _rt.cpy(t, a, na * 8)
    di = 0
    pi = 0
    bi = na
    mg = _rt.word(ms, 2)
    _rt.put(a, di, _rt.word(a, bi))
    di += 1
    bi += 1
    nb -= 1
    end = 1 if nb == 0 else 2 if na == 1 else 0  # (1: done, 2: the last of a goes after b)
    while end == 0:
        ac = 0  # (the times a and b won in a row)
        bc = 0
        if kind == 1 or kind == 2:
            while True:
                # one item at a time: scalars by selects. A step moves one side, and the loop
                # takes all of CPython's exits
                x = _rt.word(a, bi)
                y = _rt.word(t, pi)
                w = 1 if islt(kind, d, cls, x, y) else 0
                _rt.put(a, di, x if w != 0 else y)
                di += 1
                bi += w
                nb -= w
                pi += 1 - w
                na -= 1 - w
                bc = bc + 1 if w != 0 else 0
                ac = 0 if w != 0 else ac + 1
                if nb == 0 or na <= 1 or ac >= mg or bc >= mg:
                    break
        else:
            while True:
                # the others by branches, which let the CPU fetch their data early
                if keep:
                    sort_note(_rt.at(a, di), _rt.at(t, pi), na)
                if islt(kind, d, cls, _rt.word(a, bi), _rt.word(t, pi)):
                    _rt.put(a, di, _rt.word(a, bi))
                    di += 1
                    bi += 1
                    bc += 1
                    ac = 0
                    nb -= 1
                    if nb == 0 or bc >= mg:
                        break
                else:
                    _rt.put(a, di, _rt.word(t, pi))
                    di += 1
                    pi += 1
                    ac += 1
                    bc = 0
                    na -= 1
                    if na == 1 or ac >= mg:
                        break
        if nb == 0:
            end = 1
            break
        if na == 1:
            end = 2
            break
        mg += 1
        while True:
            # galloping
            mg -= 1 if mg > 1 else 0
            _rt.put(ms, 2, mg)
            if keep:
                sort_note(_rt.at(a, di), _rt.at(t, pi), na)
            k = gallop(kind, d, cls, _rt.word(a, bi), _rt.at(t, pi), na, 0, True)
            ac = k
            if k != 0:
                _rt.cpy(_rt.at(a, di), _rt.at(t, pi), k * 8)
                di += k
                pi += k
                na -= k
                if na == 1:
                    end = 2
                    break
                if na == 0:
                    end = 1
                    break
            _rt.put(a, di, _rt.word(a, bi))
            di += 1
            bi += 1
            nb -= 1
            if nb == 0:
                end = 1
                break
            if keep:
                sort_note(_rt.at(a, di), _rt.at(t, pi), na)
            k = gallop(kind, d, cls, _rt.word(t, pi), _rt.at(a, bi), nb, 0, False)
            bc = k
            if k != 0:
                _rt.move(_rt.at(a, di), _rt.at(a, bi), k * 8)
                di += k
                bi += k
                nb -= k
                if nb == 0:
                    end = 1
                    break
            _rt.put(a, di, _rt.word(t, pi))
            di += 1
            pi += 1
            na -= 1
            if na == 1:
                end = 2
                break
            if ac < 7 and bc < 7:  # (MIN_GALLOP)
                break
        if end != 0:
            break
        mg += 1  # (leaving galloping mode is penalized)
        _rt.put(ms, 2, mg)
    if end == 1:
        if na != 0:
            _rt.cpy(_rt.at(a, di), _rt.at(t, pi), na * 8)
    else:
        _rt.move(_rt.at(a, di), _rt.at(a, bi), nb * 8)
        _rt.put(a, di + nb, _rt.word(t, pi))


@_rt.inline
@_rt.unchecked
def merge_hi(ms: _rt.Ptr, kind: int, d: _rt.Ptr, cls: int, a: _rt.Ptr, na: int, nb: int, keep: bool) -> None:
    # na > nb: run b goes to the buffer, and the merge fills a[:na + nb] from the right. The next
    # slot is a[di - 1], a's last item a[ai - 1], b's t[bi - 1]
    t = getmem(ms, kind, nb)
    _rt.cpy(t, _rt.at(a, na), nb * 8)
    di = na + nb
    ai = na
    bi = nb
    mg = _rt.word(ms, 2)
    di -= 1
    ai -= 1
    _rt.put(a, di, _rt.word(a, ai))
    na -= 1
    end = 1 if na == 0 else 2 if nb == 1 else 0  # (1: done, 2: the first of b goes before a)
    while end == 0:
        ac = 0
        bc = 0
        if kind == 1 or kind == 2:
            while True:
                x = _rt.word(t, bi - 1)
                y = _rt.word(a, ai - 1)
                w = 1 if islt(kind, d, cls, x, y) else 0
                di -= 1
                _rt.put(a, di, y if w != 0 else x)
                ai -= w
                na -= w
                bi -= 1 - w
                nb -= 1 - w
                ac = ac + 1 if w != 0 else 0
                bc = 0 if w != 0 else bc + 1
                if na == 0 or nb <= 1 or ac >= mg or bc >= mg:
                    break
        else:
            while True:
                if keep:
                    sort_note(_rt.at(a, di - nb), t, nb)
                if islt(kind, d, cls, _rt.word(t, bi - 1), _rt.word(a, ai - 1)):
                    di -= 1
                    ai -= 1
                    _rt.put(a, di, _rt.word(a, ai))
                    ac += 1
                    bc = 0
                    na -= 1
                    if na == 0 or ac >= mg:
                        break
                else:
                    di -= 1
                    bi -= 1
                    _rt.put(a, di, _rt.word(t, bi))
                    bc += 1
                    ac = 0
                    nb -= 1
                    if nb == 1 or bc >= mg:
                        break
        if na == 0:
            end = 1
            break
        if nb == 1:
            end = 2
            break
        mg += 1
        while True:
            mg -= 1 if mg > 1 else 0
            _rt.put(ms, 2, mg)
            if keep:
                sort_note(_rt.at(a, di - nb), t, nb)
            k = na - gallop(kind, d, cls, _rt.word(t, bi - 1), a, na, na - 1, True)
            ac = k
            if k != 0:
                di -= k
                ai -= k
                _rt.move(_rt.at(a, di), _rt.at(a, ai), k * 8)
                na -= k
                if na == 0:
                    end = 1
                    break
            di -= 1
            bi -= 1
            _rt.put(a, di, _rt.word(t, bi))
            nb -= 1
            if nb == 1:
                end = 2
                break
            if keep:
                sort_note(_rt.at(a, di - nb), t, nb)
            k = nb - gallop(kind, d, cls, _rt.word(a, ai - 1), t, nb, nb - 1, False)
            bc = k
            if k != 0:
                di -= k
                bi -= k
                _rt.cpy(_rt.at(a, di), _rt.at(t, bi), k * 8)
                nb -= k
                if nb == 1:
                    end = 2
                    break
                if nb == 0:
                    end = 1
                    break
            di -= 1
            ai -= 1
            _rt.put(a, di, _rt.word(a, ai))
            na -= 1
            if na == 0:
                end = 1
                break
            if ac < 7 and bc < 7:
                break
        if end != 0:
            break
        mg += 1
        _rt.put(ms, 2, mg)
    if end == 1:
        if nb != 0:
            _rt.cpy(_rt.at(a, di - nb), t, nb * 8)
    else:
        di -= na
        ai -= na
        _rt.move(_rt.at(a, di), _rt.at(a, ai), na * 8)
        _rt.put(a, di - 1, _rt.word(t, bi - 1))


@_rt.noinline
@_rt.unchecked
def merge_keep(ms: _rt.Ptr, kind: int, d: _rt.Ptr, cls: int, a: _rt.Ptr, na: int, nb: int) -> None:
    # the merges that note where the items only in the buffer go back (a program with try or with)
    if na <= nb:
        merge_lo(ms, kind, d, cls, a, na, nb, True)
    else:
        merge_hi(ms, kind, d, cls, a, na, nb, True)


@_rt.noinline
@_rt.unchecked
def merge_at(ms: _rt.Ptr, items: _rt.Ptr, kind: int, d: _rt.Ptr, cls: int, i: int) -> None:
    # merge pending runs i and i + 1
    r = 5 + 3 * i
    a = _rt.at(items, _rt.word(ms, r))
    na = _rt.word(ms, r + 1)
    nb = _rt.word(ms, r + 4)
    _rt.put(ms, r + 1, na + nb)
    if i == _rt.word(ms, 3) - 3:
        _rt.put(ms, r + 3, _rt.word(ms, r + 6))
        _rt.put(ms, r + 4, _rt.word(ms, r + 7))
        _rt.put(ms, r + 5, _rt.word(ms, r + 8))
    _rt.put(ms, 3, _rt.word(ms, 3) - 1)
    # a[:k] and then b[nb:] are in place already
    k = gallop(kind, d, cls, _rt.word(a, na), a, na, 0, True)
    a = _rt.at(a, k)
    na -= k
    if na == 0:
        return
    nb = gallop(kind, d, cls, _rt.word(a, na - 1), _rt.at(a, na), nb, nb - 1, False)
    if nb == 0:
        return
    if pys_rt_eh() != 0 and not _rt.null(keep_u()):
        merge_keep(ms, kind, d, cls, a, na, nb)
        _rt.put(keep_u(), 7, 0)  # (every item is in the array again)
    elif na <= nb:
        merge_lo(ms, kind, d, cls, a, na, nb, False)
    else:
        merge_hi(ms, kind, d, cls, a, na, nb, False)


@_rt.unchecked
def found_new_run(ms: _rt.Ptr, items: _rt.Ptr, kind: int, d: _rt.Ptr, cls: int, n2: int) -> None:
    # powersort: merge the runs below of greater power than the boundary before a new run of n2
    np = _rt.word(ms, 3)
    if np == 0:
        return
    r = 5 + 3 * (np - 1)
    n = _rt.word(ms, 4)
    a = 2 * _rt.word(ms, r) + _rt.word(ms, r + 1)  # (powerloop: twice the two runs' midpoints)
    b = a + _rt.word(ms, r + 1) + n2
    power = 0
    while True:
        # the first bit where a/n and b/n differ
        power += 1
        if a >= n:
            a -= n
            b -= n
        elif b >= n:
            break
        a <<= 1
        b <<= 1
    while _rt.word(ms, 3) > 1 and _rt.word(ms, 5 + 3 * (_rt.word(ms, 3) - 2) + 2) > power:
        merge_at(ms, items, kind, d, cls, _rt.word(ms, 3) - 2)
    _rt.put(ms, 5 + 3 * (_rt.word(ms, 3) - 1) + 2, power)


@_rt.unchecked
def list_has_big(l: _rt.Ptr) -> bool:
    # does l hold an item past 64 bits
    if not _rt.null(_rt.getp(l, "List.ids")) and pys_rt_opt_in() != 0:
        for i in range(_rt.get(l, "List.len")):
            if not _rt.null(pys_rt_lbig(l, i)):
                return True
    return False


@_rt.unchecked
def big_at_cmp(v: _rt.Ptr, x: int, y: int) -> int:
    # promoting ints v[x] and v[y] of an array of two words each, the value where it fits and
    # else 0, then its Mpz or null
    return pys_big_cmp(_rt.word(v, 2 * x), _rt.ptr(_rt.word(v, 2 * x + 1)), _rt.word(v, 2 * y), _rt.ptr(_rt.word(v, 2 * y + 1)))


@_rt.unchecked
def big_at_swap(v: _rt.Ptr, x: int, y: int) -> None:
    lo = _rt.word(v, 2 * x)
    hi = _rt.word(v, 2 * x + 1)
    _rt.put(v, 2 * x, _rt.word(v, 2 * y))
    _rt.put(v, 2 * x + 1, _rt.word(v, 2 * y + 1))
    _rt.put(v, 2 * y, lo)
    _rt.put(v, 2 * y + 1, hi)


@_rt.unchecked
def big_sift(v: _rt.Ptr, i: int, n: int) -> None:
    # heapsort's sift of v[i] down the max-heap v[0, n)
    c = 2 * i + 1
    while c < n:
        if c + 1 < n and big_at_cmp(v, c, c + 1) < 0:
            c += 1
        if big_at_cmp(v, i, c) >= 0:
            return
        big_at_swap(v, i, c)
        i = c
        c = 2 * i + 1


@_rt.unchecked
def big_ranks(k: _rt.Ptr) -> _rt.Ptr:
    # k's ints, some past 64 bits (BIGIDS), as their ranks: 64-bit ints in their order. (An int's
    # comparisons run no code of the program's.)
    n = _rt.get(k, "List.len")
    if n > 576460752303423487:
        pys_rt_oom()
    v = pys_alloc(n * 16)  # (scanned: Mpz pointers)
    for i in range(n):
        x = pys_rt_lbig(k, i)
        _rt.put(v, 2 * i, _rt.word(_rt.getp(k, "List.a"), i) if _rt.null(x) else 0)
        _rt.put(v, 2 * i + 1, _rt.addr(x))
    i = n // 2
    while i > 0:
        i -= 1
        big_sift(v, i, n)
    i = n - 1
    while i > 0:
        big_at_swap(v, 0, i)
        big_sift(v, 0, i)
        i -= 1
    m = 0
    for i in range(n):
        if m == 0 or big_at_cmp(v, i, m - 1) != 0:
            _rt.put(v, 2 * m, _rt.word(v, 2 * i))
            _rt.put(v, 2 * m + 1, _rt.word(v, 2 * i + 1))
            m += 1
    r = pys_list_new_atomic(n)
    for i in range(n):
        x = pys_rt_lbig(k, i)
        xlo = _rt.word(_rt.getp(k, "List.a"), i) if _rt.null(x) else 0
        lo = 0
        hi = m - 1
        while lo < hi:
            mid = lo + (hi - lo) // 2
            if pys_big_cmp(_rt.word(v, 2 * mid), _rt.ptr(_rt.word(v, 2 * mid + 1)), xlo, x) < 0:
                lo = mid + 1
            else:
                hi = mid
        _rt.put(_rt.getp(r, "List.a"), i, lo)
    _rt.set(r, "List.len", n)
    return r


@_rt.unchecked
def big_merge_sort(v: _rt.Ptr, t: _rt.Ptr, n: int) -> None:
    # the Mpzs v[0, n) by value, through t (n words)
    w = 1
    while w < n:
        lo = 0
        while lo < n:
            mid = lo + w if lo + w < n else n
            hi = lo + 2 * w if lo + 2 * w < n else n
            i = lo
            j = mid
            k = lo
            while i < mid and j < hi:
                if pys_mpz_cmp(_rt.ptr(_rt.word(v, j)), _rt.ptr(_rt.word(v, i))) < 0:
                    _rt.put(t, k, _rt.word(v, j))
                    j += 1
                else:
                    _rt.put(t, k, _rt.word(v, i))
                    i += 1
                k += 1
            while i < mid:
                _rt.put(t, k, _rt.word(v, i))
                i += 1
                k += 1
            while j < hi:
                _rt.put(t, k, _rt.word(v, j))
                j += 1
                k += 1
            lo += 2 * w
        _rt.cpy(v, t, n * 8)
        w *= 2


@_rt.unchecked
def big_sort(l: _rt.Ptr, d: str, reverse: int) -> None:
    # sort() of a list of ints that holds some past 64 bits (BIGIDS): those that are negative go
    # before every 64-bit int and the others after them, so the 64-bit ints sort as before and
    # only the others are compared as Mpzs. (An int's comparisons run no code of the program's,
    # and equal ints cannot be told apart, so this order is the sort's.)
    n = _rt.get(l, "List.len")
    ids = _rt.getp(l, "List.ids")
    if n > 576460752303423487:
        pys_rt_oom()
    b = pys_alloc(n * 16)  # (scanned: the Mpzs, then the merge's room)
    a = _rt.getp(l, "List.a")
    k = 0
    nb = 0
    neg = 0
    for i in range(n):
        m = pys_rt_lbig(l, i)
        if not _rt.null(m):
            _rt.put(b, nb, _rt.addr(m))
            nb += 1
            if _rt.get(m, "Mpz.size") < 0:
                neg += 1
        else:
            _rt.put(a, k, _rt.word(a, i))
            k += 1
    _rt.set(l, "List.len", k)
    _rt.setp(l, "List.ids", _rt.nil())
    pys_rt_sort_items(l, d, 0)
    _rt.set(l, "List.len", n)
    _rt.setp(l, "List.ids", ids)
    big_merge_sort(b, _rt.at(b, nb), nb)
    a = _rt.getp(l, "List.a")
    _rt.move(_rt.at(a, neg), a, k * 8)
    for i in range(n):
        w = _rt.word(b, i) if i < neg else _rt.word(b, i - k) if i >= neg + k else 0
        if w != 0:
            _rt.put(a, i, -9223372036854775807 - 1)
        _rt.put(ids, i + 1, w)
    if reverse != 0:
        rev_words(a, n)
        rev_words(_rt.at(ids, 1), n)


@_rt.unchecked
def pys_list_sort_r(l: _rt.Ptr, d: str, reverse: int) -> None:
    if pys_rt_big_list(l) != 0 and not list_has_big(l):
        # (promoting ints that fit: no companion entry to move)
        ids = _rt.getp(l, "List.ids")
        _rt.setp(l, "List.ids", _rt.nil())
        pys_list_sort_r(l, d, reverse)
        _rt.setp(l, "List.ids", ids)
        return
    if pys_rt_big_list(l) != 0:
        big_sort(l, d, reverse)
        return
    if not _rt.null(_rt.getp(l, "List.ids")) and pys_rt_opt_in() != 0:
        # Numeric comparisons cannot call user code. Records of the number and its box move
        # through the same stable timsort, which keeps NaNs' order. They sort by K and the items'
        # whole descriptor (K?i for int | None: K? alone would compare the boxes), and the list
        # gives its items up meanwhile, as for key=, so that a comparison with None that raises
        # leaves them in the order the sort reached
        dn = len(d)
        kd = pys_rt_raw(_rt.sizeof("Str") + dn + 2)
        _rt.set(kd, "Str.len", dn + 1)
        _rt.set(kd, "Str.dict_hash", 0)
        _rt.set(kd, "Str.chars1", dn + 2)
        _rt.put_byte(str_bytes(_rt.as_str(kd)), 0, ord("K"))
        _rt.cpy(_rt.offset(str_bytes(_rt.as_str(kd)), 1), str_bytes(d), dn + 1)
        t = pys_list_take(l)
        pys_list_sort_r(pys_list_keyed(t, t, 1), _rt.as_str(kd), reverse)
        pys_list_give(t)
        return
    pys_rt_sort_items(l, d, reverse)


@_rt.unchecked
def pys_rt_sort_items(l: _rt.Ptr, d: str, reverse: int) -> None:
    # the timsort of l's items, which have no companion to move with them (big_sort sorts the
    # ints that fit with it)
    n = _rt.get(l, "List.len")
    cap = _rt.get(l, "List.cap")
    a = _rt.getp(l, "List.a")
    c = _rt.byte_at(str_bytes(d), 0)
    kind = 1 if c == ord("i") or c == ord("b") else 2 if c == ord("f") else 3 if c == ord("s") else 4 if c == ord("O") else 0
    cls = pys_rt_ocls(_rt.offset(str_bytes(d), 1)) if c == ord("O") else 0
    ms = _rt.words(197)
    _rt.put(ms, 0, 0)
    _rt.put(ms, 1, 0)
    _rt.put(ms, 2, 7)  # (MIN_GALLOP)
    _rt.put(ms, 3, 0)
    _rt.put(ms, 4, n)
    eh = pys_rt_eh()
    u = _rt.nil()
    outer = keep_u()
    if eh != 0 and n > 1 and (kind == 4 or kind == 0):
        u = sort_guard(l, a, n, cap, 1 if reverse != 0 else 0)  # (a comparison may raise into a try)
    if eh != 0:
        set_keep_u(u)
    _rt.set(l, "List.len", 0)
    _rt.set(l, "List.cap", 0)
    _rt.setp(l, "List.a", sorting())
    if n > 1:
        if reverse != 0:
            rev_words(a, n)  # (reverse=True: reverse, sort stably, reverse back)
        m = n
        r = 0
        while m >= 64:
            # merge_compute_minrun
            r |= m & 1
            m >>= 1
        m += r
        lo = 0
        while lo < n:
            k = count_run(kind, str_bytes(d), cls, _rt.at(a, lo), n - lo)
            if k < m:
                f = n - lo if n - lo < m else m
                binarysort(kind, str_bytes(d), cls, _rt.at(a, lo), f, k)  # (extended to minrun)
                k = f
            found_new_run(ms, a, kind, str_bytes(d), cls, k)
            np = _rt.word(ms, 3)
            _rt.put(ms, 5 + 3 * np, lo)
            _rt.put(ms, 6 + 3 * np, k)
            _rt.put(ms, 7 + 3 * np, 0)
            _rt.put(ms, 3, np + 1)
            lo += k
        while _rt.word(ms, 3) > 1:
            # merge_force_collapse
            i = _rt.word(ms, 3) - 2
            if i > 0 and _rt.word(ms, 5 + 3 * (i - 1) + 1) < _rt.word(ms, 5 + 3 * (i + 1) + 1):
                i -= 1
            merge_at(ms, a, kind, str_bytes(d), cls, i)
        if reverse != 0:
            rev_words(a, n)
    if eh != 0:
        set_keep_u(outer)
        if not _rt.null(u):
            pys_unwind_pop()
    if _rt.addr(_rt.getp(l, "List.a")) != _rt.addr(sorting()):
        # (items added meanwhile are dropped, as in CPython)
        if eh != 0:
            _rt.set(l, "List.len", n)
            _rt.set(l, "List.cap", cap)
            _rt.setp(l, "List.a", a)
        raise ValueError("list modified during sort")
    _rt.set(l, "List.len", n)
    _rt.set(l, "List.cap", cap)
    _rt.setp(l, "List.a", a)


def pys_list_sort(l: _rt.Ptr, d: str) -> None:
    pys_list_sort_r(l, d, 0)


@_rt.unchecked
def pys_list_keyed(l: _rt.Ptr, keys: _rt.Ptr, taken: int) -> _rt.Ptr:
    # key= (sorted(xs, key=f), xs.sort(key=f)): CPython sorts the keys and moves the values with
    # them. Here each key and its value make a record {key, value}, and a list of the records
    # sorts by the descriptor K followed by the keys' (opv compares two records' first slots),
    # so that the sort makes CPython's comparisons, in its order; the values go back in the
    # records' order (pys_list_unkey). xs.sort(key=f) gives its items up while compiled code
    # calls f on each (pys_list_take, with the unwind action that gives them back).
    # A list of numbers with identities sorts through the same records, its items their own keys,
    # so each box moves with its number
    if not _rt.null(_rt.getp(l, "List.ids")) and pys_rt_opt_in() != 0:
        pys_list_identity(l, _rt.word(_rt.getp(l, "List.ids"), 0))
    if list_has_big(keys):
        keys = big_ranks(keys)  # (ints past 64 bits: sorted by their ranks)
    n = _rt.get(l, "List.len")
    boxed = not _rt.null(_rt.getp(l, "List.ids")) and pys_rt_opt_in() != 0
    width = 3 if boxed else 2
    if boxed and n > _rt.udiv(9223372036854775799, width * 8):
        pys_rt_oom()
    r = pys_alloc(n * width * 8 + 8)
    p = pys_list_new(n)
    for i in range(n):
        _rt.put(r, width * i, _rt.word(_rt.getp(keys, "List.a"), i))
        _rt.put(r, width * i + 1, _rt.word(_rt.getp(l, "List.a"), i))
        if boxed:
            _rt.put(r, width * i + 2, _rt.word(_rt.getp(l, "List.ids"), i + 1))
        _rt.put(_rt.getp(p, "List.a"), i, _rt.addr(_rt.at(r, width * i)))
    _rt.set(p, "List.len", n)
    if taken != 0:
        _rt.put(taken_words(l), 1, _rt.addr(p))  # (l is what pys_list_take returned)
    return p


@_rt.unchecked
def pys_list_unkey(l: _rt.Ptr, p: _rt.Ptr) -> None:
    # the values of the sorted records p back into l
    for i in range(_rt.get(p, "List.len")):
        rec = _rt.ptr(_rt.word(_rt.getp(p, "List.a"), i))
        _rt.put(_rt.getp(l, "List.a"), i, _rt.word(rec, 1))
        if not _rt.null(_rt.getp(l, "List.ids")) and pys_rt_opt_in() != 0:
            _rt.put(_rt.getp(l, "List.ids"), i + 1, _rt.word(rec, 2))


# xs.sort(key=f) gives its items up while compiled code calls f on each (pys_list_take), as
# CPython's list does: it looks empty meanwhile, a change to it makes the sort fail afterwards
# (pys_list_give), and a raise gives it its items back (pys_rt_untake, the unwind action): as they
# were if a key call raised, else in the order the sort reached when a comparison raised. A list
# of numbers with identity companions sorts through the same records and take/give, its items
# being their own keys, so each box moves with its number. What take returns is a List of the
# items, then two words: the list that gave them up, and the records that sort them (0 until
# pys_list_keyed makes them)
@_rt.inline
def taken_words(t: _rt.Ptr) -> _rt.Ptr:
    return _rt.offset(t, _rt.sizeof("List"))


def pys_list_take(l: _rt.Ptr) -> _rt.Ptr:
    t = pys_alloc(_rt.sizeof("List") + 16 - 1)  # (the allocator adds its byte of slack)
    _rt.set(t, "List.len", _rt.get(l, "List.len"))
    _rt.set(t, "List.cap", _rt.get(l, "List.cap"))
    _rt.setp(t, "List.a", _rt.getp(l, "List.a"))
    _rt.setp(t, "List.ids", _rt.getp(l, "List.ids"))
    _rt.put(taken_words(t), 0, _rt.addr(l))
    _rt.put(taken_words(t), 1, 0)
    if not _rt.null(_rt.getp(l, "List.ids")) and pys_rt_opt_in() != 0:
        _rt.setp(l, "List.ids", pys_rt_empty_identity(_rt.word(_rt.getp(l, "List.ids"), 0)))
    _rt.set(l, "List.len", 0)
    _rt.set(l, "List.cap", 0)
    _rt.setp(l, "List.a", sorting())
    if pys_rt_eh() != 0:
        pys_unwind_push(_rt.fn("pys_rt_untake"), t)
    return t


def pys_rt_untake(t: _rt.Ptr) -> None:
    # the items back into the list that gave them up, in the records' order once there are records
    # (the unwind action of pys_list_take, and the end of pys_list_give). It does not raise
    if _rt.word(taken_words(t), 1) != 0:
        pys_list_unkey(t, _rt.ptr(_rt.word(taken_words(t), 1)))
    l = _rt.ptr(_rt.word(taken_words(t), 0))
    _rt.set(l, "List.len", _rt.get(t, "List.len"))
    _rt.set(l, "List.cap", _rt.get(t, "List.cap"))
    _rt.setp(l, "List.a", _rt.getp(t, "List.a"))
    _rt.setp(l, "List.ids", _rt.getp(t, "List.ids"))


def pys_list_give(t: _rt.Ptr) -> None:
    # the items back after a sort by key=: a list changed meanwhile drops what was added, as in CPython
    changed = _rt.addr(_rt.getp(_rt.ptr(_rt.word(taken_words(t), 0)), "List.a")) != _rt.addr(sorting())
    if pys_rt_eh() != 0:
        pys_unwind_pop()
    pys_rt_untake(t)
    if changed:
        raise ValueError("list modified during sort")


# ---- lists made of a range and of a bytes


@_rt.unchecked
def pys_range_list(a: int, b: int, s: int) -> _rt.Ptr:
    # list(range(a, b, s)): allocated once at its length, as CPython does. The result stays a
    # list[int] to the compiler: its array is atomic, and nothing retypes it in place
    n = pys_range_len(a, b, s)
    if n < 0:
        raise OverflowError("Python int too large to convert to C ssize_t")
    if n > 576460752303423487:
        raise MemoryError
    l = pys_list_make(n, 1)
    items = _rt.getp(l, "List.a")
    i = 0
    while i < n:
        _rt.put(items, i, _rt.wrap_add(a, _rt.wrap_mul(i, s)))  # (wraps to the item)
        i += 1
    _rt.set(l, "List.len", n)
    return l


@_rt.unchecked
def pys_bytes_list(s: str) -> _rt.Ptr:
    # list(b): a list[int], whose array is atomic as the compiler makes them
    n = len(s)
    l = pys_list_make(n, 1)
    items = _rt.getp(l, "List.a")
    b = str_bytes(s)
    i = 0
    while i < n:
        _rt.put(items, i, _rt.byte_at(b, i))
        i += 1
    _rt.set(l, "List.len", n)
    return l
