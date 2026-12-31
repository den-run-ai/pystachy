"""Sets: a part of the runtime written in the subset, which runtime.py names.

Sections:
    sets: CPython's table (runtime.c's Set)

tools/split_runtime.py writes this docstring and the imports below it from its table of
sections; run it with --fix after adding a section or using a name of another part.
"""
import _rt

from runtime_py.lists import (
    big_companion, pys_alloc, pys_alloc_atomic, pys_list_make, pys_rt_atomic_items, pys_rt_lbig,
    pys_rt_opt_in,
)
from runtime_py.descriptors import pys_rt_hitem, pys_rt_keymem, pys_rt_khash, pys_rt_set_eq
from runtime_py.strs import pys_str_eq


# ---------- sets: CPython's table (runtime.c's Set) ----------
# The table, its hashes and what decides a set's order are described with runtime.c's sets. keys
# and hs are arrays of mask + 1 words: hs[j] is the hash of the element in slot j, or -1 where
# the slot holds none, and keys[j] is then 0 (never used: it ends a lookup) or 1 (a dummy, which
# an insertion reuses). kb, where it is not null, holds the Mpz of each element past 64 bits.
# The hash of an int or a str is made here; runtime.c still hashes and compares the elements
# that a type descriptor describes (pys_rt_hitem, pys_rt_set_eq), whose __hash__ and __eq__ may
# run the program's code: a loop that calls them reads the table again afterwards. A probe's
# arithmetic wraps, as C's unsigned arithmetic does there, and its shift is logical.


def pys_rt_set_keyerr(s: _rt.Ptr, k: int) -> None: ...
def pys_rt_dyn_set_key(s: _rt.Ptr, k: int) -> int: ...
def pys_rt_bkeyerr(m: _rt.Ptr) -> None: ...
def pys_rt_dict_lacks(d: _rt.Ptr, k: int, h: int, m: _rt.Ptr, c: int) -> int: ...
def pys_mpz_hash(m: _rt.Ptr) -> int: ...
def pys_mpz_cmp(a: _rt.Ptr, b: _rt.Ptr) -> int: ...
def pys_rt_hash_str(s: _rt.Ptr) -> int: ...


@_rt.unchecked
def pys_rt_hash_long(v: int) -> int:
    # CPython's long_hash: |v| modulo 2**61 - 1 with v's sign, and -2 for -1
    u = _rt.wrap_sub(0, v) if v < 0 else v  # (-2**63 keeps its bits: 2**63 as an unsigned int)
    h = _rt.urem(u, 2305843009213693951)
    if v < 0:
        h = -h
    return -2 if h == -1 else h


@_rt.unchecked
def str_key_hash(k: int) -> int:
    # a str element's or key's hash, which the str keeps once made (never 0, which says it has
    # none, or -1). The hash itself is pys_hash_str's, asked for through runtime.c, where
    # tools/dictprobe.c counts the strs that are hashed
    s = _rt.ptr(k)
    h = _rt.get(s, "Str.dict_hash")
    if h == 0:
        h = pys_rt_hash_str(s)
        if h == -1:
            h = -2
        elif h == 0:
            h = 1
        _rt.set(s, "Str.dict_hash", h)
    return h


@_rt.unchecked
def set_hash(s: _rt.Ptr, k: int) -> int:
    # the hash of element k of s: kind 0 an int's, 1 a str's, else by the descriptor that kind is
    kind = _rt.get(s, "Set.kind")
    if kind == 0:
        return pys_rt_hash_long(k)
    if kind == 1:
        return str_key_hash(k)
    return pys_rt_hitem(k, kind)


@_rt.unchecked
def same_str(a: int, b: int) -> bool:
    return pys_str_eq(_rt.as_str(_rt.ptr(a)), _rt.as_str(_rt.ptr(b))) != 0


@_rt.unchecked
def probe_next(i: int, perturb: int, mask: int) -> int:
    # the slot after i's run: CPython's step, by the hash bits left in perturb
    return _rt.wrap_add(_rt.wrap_add(_rt.wrap_mul(i, 5), 1), perturb) & mask


@_rt.unchecked
def pys_rt_sbig(s: _rt.Ptr, j: int) -> _rt.Ptr:
    # the Mpz of the element in slot j where it is an int past 64 bits (its slot holds a
    # sentinel: -2**63, or -2**63 + 1), else null
    if _rt.word(_rt.getp(s, "Set.keys"), j) <= -9223372036854775807 and not _rt.null(_rt.getp(s, "Set.kb")) and pys_rt_opt_in() != 0:
        return _rt.ptr(_rt.word(_rt.getp(s, "Set.kb"), j))
    return _rt.nil()


@_rt.unchecked
def pys_rt_set_table(s: _rt.Ptr, size: int) -> None:
    # an empty table of size slots. The 8 slots of a new or cleared set are scanned whatever its
    # kind: the compiler gives an empty set from a template the kind of the type its caller
    # expects only after it is made. A larger table comes from insertions, of the set's own kind
    if size > 8:
        _rt.setp(s, "Set.keys", pys_rt_keymem(_rt.get(s, "Set.kind"), size))
    else:
        _rt.setp(s, "Set.keys", pys_alloc(size * 8))
    hs = pys_alloc_atomic(size * 8)
    _rt.fill(hs, 255, size * 8)
    _rt.setp(s, "Set.hs", hs)
    _rt.set(s, "Set.mask", size - 1)
    _rt.set(s, "Set.fill", 0)
    _rt.setp(s, "Set.kb", _rt.nil())


@_rt.unchecked
def pys_set_new(kind: int) -> _rt.Ptr:
    # (the allocator adds its byte of slack: the header keeps 64 bytes)
    s = pys_alloc(_rt.sizeof("Set") - 1)
    _rt.set(s, "Set.kind", kind)
    pys_rt_set_table(s, 8)
    return s


@_rt.unchecked
def set_look(s: _rt.Ptr, k: int, h: int) -> int:
    # set_lookkey: k's slot, else the empty one that ends its probes. A probe looks at up to
    # ten adjacent slots (one at the end of the table), then moves on. An __eq__ that changed
    # the table or the slot it compared makes the lookup start again
    while True:
        mask = _rt.get(s, "Set.mask")
        i = h & mask
        perturb = h
        again = False
        while not again:
            probes = 9 if i + 9 <= mask else 0
            j = i
            while True:
                hj = _rt.word(_rt.getp(s, "Set.hs"), j)
                if hj == h:
                    x = _rt.word(_rt.getp(s, "Set.keys"), j)
                    if x == k:
                        return j
                    kind = _rt.get(s, "Set.kind")
                    if kind == 1:
                        if same_str(x, k):
                            return j
                    elif kind > 1:
                        eq = pys_rt_set_eq(s, j, x, k, 0)
                        if eq < 0:
                            again = True
                            break
                        if eq != 0:
                            return j
                elif hj == -1 and _rt.word(_rt.getp(s, "Set.keys"), j) == 0:
                    return j
                if probes == 0:
                    break
                probes -= 1
                j += 1
            perturb = _rt.lshr(perturb, 5)
            i = probe_next(i, perturb, mask)
    return -1  # (not reached: only a return leaves the loop)


@_rt.unchecked
def pys_rt_set_clean(s: _rt.Ptr, k: int, h: int) -> int:
    # set_insert_clean: k into a table that has no dummy, nor k; its slot
    mask = _rt.get(s, "Set.mask")
    hs = _rt.getp(s, "Set.hs")
    i = h & mask
    perturb = h
    e = i
    while True:
        e = i
        if _rt.word(hs, e) == -1:
            break
        if i + 9 <= mask:
            j = 0
            while j < 9:
                e += 1
                if _rt.word(hs, e) == -1:
                    break
                j += 1
            if j < 9:
                break
        perturb = _rt.lshr(perturb, 5)
        i = probe_next(i, perturb, mask)
    _rt.put(_rt.getp(s, "Set.keys"), e, k)
    _rt.put(hs, e, h)
    return e


@_rt.unchecked
def big_sentinel(h: int) -> int:
    # what the slot of an element past 64 bits of hash h holds: -2**63, or -2**63 + 1 where h
    # is -2**63's own hash (-4), so that no 64-bit element of its hash is its sentinel
    return -9223372036854775807 if h == -4 else -9223372036854775807 - 1


@_rt.unchecked
def set_big_find(s: _rt.Ptr, m: _rt.Ptr, h: int) -> int:
    # the slot of element m, an int past 64 bits of hash h; else -1 less the slot that takes it:
    # the last dummy its probes passed, or the empty slot that ends them (which holds no key)
    k = big_sentinel(h)
    mask = _rt.get(s, "Set.mask")
    hs = _rt.getp(s, "Set.hs")
    keys = _rt.getp(s, "Set.keys")
    i = h & mask
    perturb = h
    free = -1
    while True:
        probes = 9 if i + 9 <= mask else 0
        j = i
        while True:
            hj = _rt.word(hs, j)
            if hj == h and _rt.word(keys, j) == k:
                x = pys_rt_sbig(s, j)
                if not _rt.null(x) and (x is m or pys_mpz_cmp(x, m) == 0):
                    return j
            elif hj == -1:
                if _rt.word(keys, j) == 0:
                    return -1 - (free if free >= 0 else j)
                free = j
            if probes == 0:
                break
            probes -= 1
            j += 1
        perturb = _rt.lshr(perturb, 5)
        i = probe_next(i, perturb, mask)
    return -1  # (not reached)


@_rt.cold
@_rt.unchecked
def set_big_put(s: _rt.Ptr, j: int, m: _rt.Ptr) -> None:
    # slot j's element is past 64 bits: its Mpz m, in kb, which the first one makes
    if _rt.null(_rt.getp(s, "Set.kb")):
        _rt.setp(s, "Set.kb", pys_alloc((_rt.get(s, "Set.mask") + 1) * 8))
    _rt.put(_rt.getp(s, "Set.kb"), j, _rt.addr(m))


@_rt.unchecked
def set_resize(s: _rt.Ptr, minused: int) -> None:
    # set_table_resize: the first size above minused, without dummies
    size = 8
    m = _rt.get(s, "Set.mask")
    keys = _rt.getp(s, "Set.keys")
    hs = _rt.getp(s, "Set.hs")
    kb = _rt.getp(s, "Set.kb")
    while size <= minused:
        size = size << 1
    if size == 8 and m == 7 and _rt.get(s, "Set.fill") == _rt.get(s, "Set.len"):
        return  # (the small table without dummies stays as it is)
    pys_rt_set_table(s, size)
    _rt.set(s, "Set.fill", _rt.get(s, "Set.len"))
    i = 0
    if _rt.null(kb):
        while i <= m:
            h = _rt.word(hs, i)
            if h != -1:
                pys_rt_set_clean(s, _rt.word(keys, i), h)
            i += 1
        return
    while i <= m:
        h = _rt.word(hs, i)
        if h != -1:
            k = _rt.word(keys, i)
            e = pys_rt_set_clean(s, k, h)
            if k <= -9223372036854775807 and _rt.word(kb, i) != 0:
                set_big_put(s, e, _rt.ptr(_rt.word(kb, i)))
        i += 1


@_rt.unchecked
def set_grown(s: _rt.Ptr) -> int:
    # the elements a rebuilt table is sized for: 4 times those it has (2 times above 50000)
    n = _rt.get(s, "Set.len")
    return n * 2 if n > 50000 else n * 4


@_rt.unchecked
def set_add(s: _rt.Ptr, k: int, h: int) -> None:
    # set_add_entry: k, whose hash is h, unless an equal element is there; into the last dummy
    # its probes passed, else the empty slot that ends them. An __eq__ that changed the table or
    # the slot it compared makes it start again, and so does one that filled that dummy (or
    # dropped it, in a rebuild of the small table): k would overwrite another element
    while True:
        mask = _rt.get(s, "Set.mask")
        i = h & mask
        perturb = h
        free = -1
        again = False
        while not again:
            probes = 9 if i + 9 <= mask else 0
            j = i
            while True:
                hj = _rt.word(_rt.getp(s, "Set.hs"), j)
                if hj == h:
                    x = _rt.word(_rt.getp(s, "Set.keys"), j)
                    if x == k:
                        return
                    kind = _rt.get(s, "Set.kind")
                    if kind == 1:
                        if same_str(x, k):
                            return
                    elif kind > 1:
                        eq = pys_rt_set_eq(s, j, x, k, 1)
                        if eq < 0:
                            again = True
                            break
                        if eq != 0:
                            return
                elif hj == -1:
                    keys = _rt.getp(s, "Set.keys")
                    if _rt.word(keys, j) != 0:
                        free = j
                    else:
                        hs = _rt.getp(s, "Set.hs")
                        if free >= 0:
                            if _rt.get(s, "Set.kind") > 1 and not (_rt.word(hs, free) == -1 and _rt.word(keys, free) != 0):
                                again = True
                                break
                            _rt.put(keys, free, k)
                            _rt.put(hs, free, h)
                            _rt.set(s, "Set.len", _rt.get(s, "Set.len") + 1)
                            return
                        _rt.put(keys, j, k)
                        _rt.put(hs, j, h)
                        _rt.set(s, "Set.len", _rt.get(s, "Set.len") + 1)
                        fill = _rt.get(s, "Set.fill") + 1
                        _rt.set(s, "Set.fill", fill)
                        if fill * 5 >= mask * 3:
                            set_resize(s, set_grown(s))
                        return
                if probes == 0:
                    break
                probes -= 1
                j += 1
            perturb = _rt.lshr(perturb, 5)
            i = probe_next(i, perturb, mask)


@_rt.unchecked
def set_discard(s: _rt.Ptr, k: int, h: int) -> bool:
    # set_discard_entry: was k there (s's table as it is once the lookup is done: an __eq__ may
    # replace it)
    j = set_look(s, k, h)
    hs = _rt.getp(s, "Set.hs")
    if _rt.word(hs, j) == -1:
        return False
    _rt.put(_rt.getp(s, "Set.keys"), j, 1)
    _rt.put(hs, j, -1)
    _rt.set(s, "Set.len", _rt.get(s, "Set.len") - 1)
    return True


@_rt.unchecked
def set_has(s: _rt.Ptr, k: int, h: int) -> bool:
    j = set_look(s, k, h)
    return _rt.word(_rt.getp(s, "Set.hs"), j) != -1


@_rt.unchecked
def set_big_add(s: _rt.Ptr, m: _rt.Ptr, h: int) -> None:
    # set_add, set_discard and set_has of m, an int past 64 bits of hash h
    j = set_big_find(s, m, h)
    if j >= 0:
        return
    j = -1 - j
    keys = _rt.getp(s, "Set.keys")
    dummy = _rt.word(keys, j) != 0
    _rt.put(keys, j, big_sentinel(h))
    _rt.put(_rt.getp(s, "Set.hs"), j, h)
    set_big_put(s, j, m)
    _rt.set(s, "Set.len", _rt.get(s, "Set.len") + 1)
    if not dummy:
        fill = _rt.get(s, "Set.fill") + 1
        _rt.set(s, "Set.fill", fill)
        if fill * 5 >= _rt.get(s, "Set.mask") * 3:
            set_resize(s, set_grown(s))


@_rt.unchecked
def set_big_discard(s: _rt.Ptr, m: _rt.Ptr, h: int) -> bool:
    j = set_big_find(s, m, h)
    if j < 0:
        return False
    _rt.put(_rt.getp(s, "Set.keys"), j, 1)
    _rt.put(_rt.getp(s, "Set.hs"), j, -1)
    _rt.put(_rt.getp(s, "Set.kb"), j, 0)
    _rt.set(s, "Set.len", _rt.get(s, "Set.len") - 1)
    return True


@_rt.unchecked
def set_add_any(s: _rt.Ptr, k: int, h: int, m: _rt.Ptr) -> None:
    # the same of element k of hash h, past 64 bits where its Mpz m is not null: for an element
    # taken from a table (pys_rt_sbig) or a list (pys_rt_lbig)
    if _rt.null(m):
        set_add(s, k, h)
    else:
        set_big_add(s, m, h)


@_rt.unchecked
def set_discard_any(s: _rt.Ptr, k: int, h: int, m: _rt.Ptr) -> bool:
    return set_discard(s, k, h) if _rt.null(m) else set_big_discard(s, m, h)


@_rt.unchecked
def set_has_any(s: _rt.Ptr, k: int, h: int, m: _rt.Ptr) -> bool:
    return set_has(s, k, h) if _rt.null(m) else set_big_find(s, m, h) >= 0


@_rt.unchecked
def set_merge(s: _rt.Ptr, o: _rt.Ptr) -> None:
    # set_merge: o's elements into s
    n = _rt.get(o, "Set.len")
    if o is s or n == 0:
        return
    if (_rt.get(s, "Set.fill") + n) * 5 >= _rt.get(s, "Set.mask") * 3:
        set_resize(s, (_rt.get(s, "Set.len") + n) * 2)
    size = _rt.get(o, "Set.mask") + 1
    if _rt.get(s, "Set.fill") == 0 and _rt.get(s, "Set.mask") == size - 1 and _rt.get(o, "Set.fill") == n:
        # tables of one size, o's without dummies: a copy
        _rt.cpy(_rt.getp(s, "Set.keys"), _rt.getp(o, "Set.keys"), size * 8)
        _rt.cpy(_rt.getp(s, "Set.hs"), _rt.getp(o, "Set.hs"), size * 8)
        if not _rt.null(_rt.getp(o, "Set.kb")):  # (s, with no fill, has no kb)
            kb = pys_alloc(size * 8)
            _rt.cpy(kb, _rt.getp(o, "Set.kb"), size * 8)
            _rt.setp(s, "Set.kb", kb)
        _rt.set(s, "Set.fill", n)
        _rt.set(s, "Set.len", n)
        return
    i = 0
    if _rt.get(s, "Set.fill") == 0:
        _rt.set(s, "Set.fill", n)
        _rt.set(s, "Set.len", n)
        while i < size:
            h = _rt.word(_rt.getp(o, "Set.hs"), i)
            if h != -1:
                e = pys_rt_set_clean(s, _rt.word(_rt.getp(o, "Set.keys"), i), h)
                m = pys_rt_sbig(o, i)
                if not _rt.null(m):
                    set_big_put(s, e, m)
            i += 1
        return
    while i <= _rt.get(o, "Set.mask"):  # (an __eq__ may change o: its table is read again)
        h = _rt.word(_rt.getp(o, "Set.hs"), i)
        if h != -1:
            set_add_any(s, _rt.word(_rt.getp(o, "Set.keys"), i), h, pys_rt_sbig(o, i))
        i += 1


@_rt.unchecked
def set_shrink(s: _rt.Ptr) -> None:
    # after a difference: a rebuild once a quarter of the slots are dummies
    if _rt.get(s, "Set.fill") - _rt.get(s, "Set.len") > _rt.lshr(_rt.get(s, "Set.mask"), 2):
        set_resize(s, set_grown(s))


@_rt.unchecked
def set_sym_update(s: _rt.Ptr, o: _rt.Ptr) -> None:
    # set_symmetric_difference_update_set. (An element's __eq__ may change the sets these loops
    # go through: each takes an element and its hash before it looks them up)
    i = 0
    while i <= _rt.get(o, "Set.mask"):
        k = _rt.word(_rt.getp(o, "Set.keys"), i)
        h = _rt.word(_rt.getp(o, "Set.hs"), i)
        if h != -1:
            m = pys_rt_sbig(o, i)
            if not set_discard_any(s, k, h, m):
                set_add_any(s, k, h, m)
        i += 1


@_rt.unchecked
def set_subset(a: _rt.Ptr, b: _rt.Ptr) -> bool:
    # set_issubset of a set
    if _rt.get(a, "Set.len") > _rt.get(b, "Set.len"):
        return False
    i = 0
    while i <= _rt.get(a, "Set.mask"):
        h = _rt.word(_rt.getp(a, "Set.hs"), i)
        if h != -1 and not set_has_any(b, _rt.word(_rt.getp(a, "Set.keys"), i), h, pys_rt_sbig(a, i)):
            return False
        i += 1
    return True


# The entry points that hash an element stay calls in a program's AOT build (@_rt.noinline), as
# runtime.c's dict lookups do: copied into every use, they made executables larger for no speed.


@_rt.noinline
@_rt.unchecked
def pys_set_add(s: _rt.Ptr, k: int) -> None:
    set_add(s, k, set_hash(s, k))


@_rt.inline
@_rt.unchecked
def set_key(s: _rt.Ptr, k: int) -> int:
    # k as an element to look up in s. In a table of a type descriptor, runtime.c's
    # pys_rt_dyn_set_key: a set looked up in a set of Any values is a frozenset of its elements
    return k if _rt.get(s, "Set.kind") <= 1 else pys_rt_dyn_set_key(s, k)


@_rt.noinline
@_rt.unchecked
def pys_set_has(s: _rt.Ptr, k: int) -> int:
    k = set_key(s, k)
    return 1 if set_has(s, k, set_hash(s, k)) else 0


@_rt.noinline
@_rt.unchecked
def pys_set_discard(s: _rt.Ptr, k: int) -> None:
    k = set_key(s, k)
    set_discard(s, k, set_hash(s, k))


@_rt.noinline
@_rt.unchecked
def pys_set_remove(s: _rt.Ptr, k: int) -> None:
    q = set_key(s, k)
    if not set_discard(s, q, set_hash(s, q)):
        pys_rt_set_keyerr(s, k)  # (the KeyError names k itself)


@_rt.unchecked
def pys_rt_set_pop_slot(s: _rt.Ptr) -> int:
    # set_pop's slot: that of the first element from the finger on
    if _rt.get(s, "Set.len") == 0:
        _rt.fail("KeyError", "'pop from an empty set'")
    mask = _rt.get(s, "Set.mask")
    hs = _rt.getp(s, "Set.hs")
    i = _rt.get(s, "Set.finger") & mask
    while _rt.word(hs, i) == -1:
        i += 1
        if i > mask:
            i = 0
    return i


@_rt.unchecked
def pys_set_slot_del(s: _rt.Ptr, j: int) -> None:
    # the element in slot j leaves a dummy
    _rt.put(_rt.getp(s, "Set.keys"), j, 1)
    _rt.put(_rt.getp(s, "Set.hs"), j, -1)
    if not _rt.null(_rt.getp(s, "Set.kb")):
        _rt.put(_rt.getp(s, "Set.kb"), j, 0)
    _rt.set(s, "Set.len", _rt.get(s, "Set.len") - 1)


@_rt.unchecked
def pys_rt_set_take(s: _rt.Ptr, i: int) -> None:
    # and the finger moves past it (set_pop)
    pys_set_slot_del(s, i)
    _rt.set(s, "Set.finger", i + 1)


@_rt.unchecked
def pys_set_big_pop(s: _rt.Ptr) -> tuple[int, _rt.Ptr]:
    # s.pop() of a set of ints, as a promoting int: its two words, by value
    i = pys_rt_set_pop_slot(s)
    m = pys_rt_sbig(s, i)
    k = _rt.word(_rt.getp(s, "Set.keys"), i)
    pys_rt_set_take(s, i)
    return (k if _rt.null(m) else 0), m


@_rt.unchecked
def pys_set_pop(s: _rt.Ptr) -> int:
    i = pys_rt_set_pop_slot(s)
    if not _rt.null(pys_rt_sbig(s, i)):
        raise OverflowError("Python int too large to convert to C long")  # (pys_set_big_pop's)
    k = _rt.word(_rt.getp(s, "Set.keys"), i)
    pys_rt_set_take(s, i)
    return k


# s.add(x), x in s, s.discard(x) and s.remove(x) of a set of ints and a promoting int x, {lo, m}:
# one that fits as its 64-bit int; past 64 bits, its Mpz m, of CPython's hash


@_rt.noinline
@_rt.unchecked
def pys_set_big_add(s: _rt.Ptr, lo: int, m: _rt.Ptr) -> None:
    if _rt.null(m):
        pys_set_add(s, lo)
    else:
        set_big_add(s, m, pys_mpz_hash(m))


@_rt.noinline
@_rt.unchecked
def pys_set_big_has(s: _rt.Ptr, lo: int, m: _rt.Ptr) -> int:
    if _rt.null(m):
        return pys_set_has(s, lo)
    return 1 if set_big_find(s, m, pys_mpz_hash(m)) >= 0 else 0


@_rt.noinline
@_rt.unchecked
def pys_set_big_discard(s: _rt.Ptr, lo: int, m: _rt.Ptr) -> None:
    if _rt.null(m):
        pys_set_discard(s, lo)
    else:
        set_big_discard(s, m, pys_mpz_hash(m))


@_rt.noinline
@_rt.unchecked
def pys_set_big_remove(s: _rt.Ptr, lo: int, m: _rt.Ptr) -> None:
    if _rt.null(m):
        pys_set_remove(s, lo)
    elif not set_big_discard(s, m, pys_mpz_hash(m)):
        pys_rt_bkeyerr(m)


def pys_set_big_key(s: _rt.Ptr, i: int) -> _rt.Ptr:
    # the Mpz of the element in slot i, where pys_set_key gave -2**63 or -2**63 + 1
    return pys_rt_sbig(s, i)


@_rt.unchecked
def pys_set_clear(s: _rt.Ptr) -> None:
    pys_rt_set_table(s, 8)
    _rt.set(s, "Set.len", 0)


@_rt.unchecked
def pys_set_copy(s: _rt.Ptr) -> _rt.Ptr:
    # set(o), s.copy() and frozenset(o) of a set o: o merged into a new set
    r = pys_set_new(_rt.get(s, "Set.kind"))
    set_merge(r, s)
    return r


def pys_set_update(s: _rt.Ptr, o: _rt.Ptr) -> None:
    # s.update(o) (s |= o) of a set o; of a list (any other iterable's items), one insertion per
    # item; of a dict, one resize for all its keys, then theirs in order
    set_merge(s, o)


@_rt.unchecked
def list_elem_hash(s: _rt.Ptr, k: int, m: _rt.Ptr) -> int:
    # the hash of a list's item k as an element of s (m: its Mpz past 64 bits), taken before a
    # lookup: an __eq__ may change the list
    return set_hash(s, k) if _rt.null(m) else pys_mpz_hash(m)


@_rt.unchecked
def pys_set_update_list(s: _rt.Ptr, l: _rt.Ptr) -> None:
    i = 0
    while i < _rt.get(l, "List.len"):
        k = _rt.word(_rt.getp(l, "List.a"), i)
        m = pys_rt_lbig(l, i)
        set_add_any(s, k, list_elem_hash(s, k, m), m)
        i += 1


@_rt.unchecked
def dict_live(d: _rt.Ptr, e: int) -> bool:
    # is entry e of dict d live: a table hashed by CPython's hash (2 on its kind) keeps -1 for a
    # hole's hash, another 0 for its hash and its key
    h = _rt.word(_rt.getp(d, "Dict.hs"), e)
    if _rt.get(d, "Dict.kind") & 2 != 0:
        return h != -1
    return h != 0 or _rt.word(_rt.getp(d, "Dict.keys"), e) != 0


@_rt.unchecked
def dict_key_big(d: _rt.Ptr, e: int) -> _rt.Ptr:
    # the Mpz of entry e's key where it is an int past 64 bits (its slot holds -2**63), else null
    if _rt.word(_rt.getp(d, "Dict.keys"), e) == -9223372036854775807 - 1 and not _rt.null(_rt.getp(d, "Dict.kb")) and pys_rt_opt_in() != 0:
        return _rt.ptr(_rt.word(_rt.getp(d, "Dict.kb"), e))
    return _rt.nil()


@_rt.unchecked
def dict_key_hash(s: _rt.Ptr, d: _rt.Ptr, e: int, c: int) -> int:
    # the set's hash of d's key e: CPython's takes the dict's, which a table hashed by CPython's
    # hash keeps (c)
    if c != 0:
        return _rt.word(_rt.getp(d, "Dict.hs"), e)
    return set_hash(s, _rt.word(_rt.getp(d, "Dict.keys"), e))


@_rt.cold
@_rt.unchecked
def set_dict_big(s: _rt.Ptr, d: _rt.Ptr, c: int, op: int) -> None:
    # s.update(d) (op 0), the removal of d's keys from s (1) and s ^= d (2) of a dict of int keys
    # that may hold a key past 64 bits, whose hash is CPython's of it: a path of its own, so that
    # the loops of the others stay as they were
    e = 0
    while e < _rt.get(d, "Dict.n"):
        if dict_live(d, e):
            m = dict_key_big(d, e)
            k = _rt.word(_rt.getp(d, "Dict.keys"), e)
            h = dict_key_hash(s, d, e, c) if _rt.null(m) else pys_mpz_hash(m)
            if op == 0 or not set_discard_any(s, k, h, m):
                if op != 1:
                    set_add_any(s, k, h, m)
        e += 1


@_rt.unchecked
def dict_has_big_keys(d: _rt.Ptr) -> bool:
    return not _rt.null(_rt.getp(d, "Dict.kb")) and pys_rt_opt_in() != 0


@_rt.unchecked
def pys_set_update_dict(s: _rt.Ptr, d: _rt.Ptr) -> None:
    c = pys_rt_khash(_rt.get(d, "Dict.kind"))
    if (_rt.get(s, "Set.fill") + _rt.get(d, "Dict.len")) * 5 >= _rt.get(s, "Set.mask") * 3:
        set_resize(s, (_rt.get(s, "Set.len") + _rt.get(d, "Dict.len")) * 2)
    if dict_has_big_keys(d):
        set_dict_big(s, d, c, 0)
        return
    e = 0
    while e < _rt.get(d, "Dict.n"):
        if dict_live(d, e):
            set_add(s, _rt.word(_rt.getp(d, "Dict.keys"), e), dict_key_hash(s, d, e, c))
        e += 1


def pys_set_union_more(r: _rt.Ptr, s: _rt.Ptr, o: _rt.Ptr) -> None:
    # s.union(..., o, ...) after the first: o, unless it is s itself (r: the union so far)
    if o is not s:
        set_merge(r, o)


def pys_set_or(a: _rt.Ptr, b: _rt.Ptr) -> _rt.Ptr:
    r = pys_set_copy(a)
    if b is not a:
        set_merge(r, b)
    return r


@_rt.unchecked
def pys_set_and(a: _rt.Ptr, b: _rt.Ptr) -> _rt.Ptr:
    # s & o (set_intersection): the elements of the smaller set (o if both have as many), in its
    # order, that the other has
    if a is b:
        return pys_set_copy(a)
    r = pys_set_new(_rt.get(a, "Set.kind"))
    if _rt.get(b, "Set.len") > _rt.get(a, "Set.len"):
        t = a
        a = b
        b = t
    i = 0
    while i <= _rt.get(b, "Set.mask"):
        k = _rt.word(_rt.getp(b, "Set.keys"), i)
        h = _rt.word(_rt.getp(b, "Set.hs"), i)
        if h != -1:
            m = pys_rt_sbig(b, i)
            if set_has_any(a, k, h, m):
                set_add_any(r, k, h, m)
        i += 1
    return r


@_rt.unchecked
def pys_set_and_list(s: _rt.Ptr, l: _rt.Ptr) -> _rt.Ptr:
    # of a list, its items in order that s has, until there are as many as s has
    r = pys_set_new(_rt.get(s, "Set.kind"))
    i = 0
    while i < _rt.get(l, "List.len"):
        k = _rt.word(_rt.getp(l, "List.a"), i)
        m = pys_rt_lbig(l, i)
        h = list_elem_hash(s, k, m)
        if set_has_any(s, k, h, m):
            set_add_any(r, k, h, m)
            if _rt.get(r, "Set.len") >= _rt.get(s, "Set.len"):
                break
        i += 1
    return r


def pys_set_assign(s: _rt.Ptr, t: _rt.Ptr) -> None:
    # s &= o and s.intersection_update(...): s takes the table of the intersection
    _rt.set(s, "Set.len", _rt.get(t, "Set.len"))
    _rt.set(s, "Set.fill", _rt.get(t, "Set.fill"))
    _rt.set(s, "Set.mask", _rt.get(t, "Set.mask"))
    _rt.setp(s, "Set.keys", _rt.getp(t, "Set.keys"))
    _rt.setp(s, "Set.hs", _rt.getp(t, "Set.hs"))
    _rt.setp(s, "Set.kb", _rt.getp(t, "Set.kb"))


@_rt.unchecked
def pys_set_isub(s: _rt.Ptr, o: _rt.Ptr) -> None:
    # s -= o and s.difference_update(o) (set_difference_update_internal): o's elements discarded
    # (those of s & o, if o is more than 8 times larger)
    if s is o:
        pys_set_clear(s)
        return
    if _rt.get(o, "Set.len") >> 3 > _rt.get(s, "Set.len"):
        o = pys_set_and(s, o)
    i = 0
    while i <= _rt.get(o, "Set.mask"):
        h = _rt.word(_rt.getp(o, "Set.hs"), i)
        if h != -1:
            set_discard_any(s, _rt.word(_rt.getp(o, "Set.keys"), i), h, pys_rt_sbig(o, i))
        i += 1
    set_shrink(s)


@_rt.unchecked
def pys_set_shrink(s: _rt.Ptr) -> None:
    # after s.difference_update() of a generator, whose items were discarded as they came: the
    # rebuild that set_difference_update_internal makes once many slots are dummies
    set_shrink(s)


@_rt.unchecked
def pys_set_isub_list(s: _rt.Ptr, l: _rt.Ptr) -> None:
    i = 0
    while i < _rt.get(l, "List.len"):
        k = _rt.word(_rt.getp(l, "List.a"), i)
        m = pys_rt_lbig(l, i)
        set_discard_any(s, k, list_elem_hash(s, k, m), m)
        i += 1
    set_shrink(s)


@_rt.unchecked
def pys_set_sub(a: _rt.Ptr, b: _rt.Ptr) -> _rt.Ptr:
    # s - o (set_difference): a copy of s less o's elements if s has more than 4 times as many,
    # else the elements of s that o has not, inserted into a new set
    if _rt.get(a, "Set.len") >> 2 > _rt.get(b, "Set.len"):
        r = pys_set_copy(a)
        pys_set_isub(r, b)
        return r
    r = pys_set_new(_rt.get(a, "Set.kind"))
    i = 0
    while i <= _rt.get(a, "Set.mask"):
        k = _rt.word(_rt.getp(a, "Set.keys"), i)
        h = _rt.word(_rt.getp(a, "Set.hs"), i)
        if h != -1:
            m = pys_rt_sbig(a, i)
            if not set_has_any(b, k, h, m):
                set_add_any(r, k, h, m)
        i += 1
    return r


def pys_set_sub_list(s: _rt.Ptr, l: _rt.Ptr) -> _rt.Ptr:
    r = pys_set_copy(s)
    pys_set_isub_list(r, l)
    return r


@_rt.unchecked
def pys_set_sub_dict(s: _rt.Ptr, d: _rt.Ptr) -> _rt.Ptr:
    # of a dict, as of a set, with its keys
    c = pys_rt_khash(_rt.get(d, "Dict.kind"))
    if _rt.get(s, "Set.len") >> 2 > _rt.get(d, "Dict.len"):
        r = pys_set_copy(s)
        if dict_has_big_keys(d):
            set_dict_big(r, d, c, 1)
        else:
            e = 0
            while e < _rt.get(d, "Dict.n"):
                if dict_live(d, e):
                    set_discard(r, _rt.word(_rt.getp(d, "Dict.keys"), e), dict_key_hash(r, d, e, c))
                e += 1
        set_shrink(r)
        return r
    r = pys_set_new(_rt.get(s, "Set.kind"))
    i = 0
    while i <= _rt.get(s, "Set.mask"):
        k = _rt.word(_rt.getp(s, "Set.keys"), i)
        h = _rt.word(_rt.getp(s, "Set.hs"), i)
        if h != -1:
            m = pys_rt_sbig(s, i)
            if pys_rt_dict_lacks(d, k, h, m, c) != 0:
                set_add_any(r, k, h, m)
        i += 1
    return r


def pys_set_xor(a: _rt.Ptr, b: _rt.Ptr) -> _rt.Ptr:
    # s ^ o (set_symmetric_difference): a new set of o's elements (a list's items, a dict's
    # keys), with each element of s then removed if it is there, else added
    r = pys_set_new(_rt.get(a, "Set.kind"))
    set_merge(r, b)
    set_sym_update(r, a)
    return r


def pys_set_xor_list(s: _rt.Ptr, l: _rt.Ptr) -> _rt.Ptr:
    r = pys_set_new(_rt.get(s, "Set.kind"))
    pys_set_update_list(r, l)
    set_sym_update(r, s)
    return r


def pys_set_xor_dict(s: _rt.Ptr, d: _rt.Ptr) -> _rt.Ptr:
    r = pys_set_new(_rt.get(s, "Set.kind"))
    pys_set_update_dict(r, d)
    set_sym_update(r, s)
    return r


def pys_set_ixor(s: _rt.Ptr, o: _rt.Ptr) -> None:
    # s ^= o and s.symmetric_difference_update(o): each element of o removed from s if it is
    # there, else added (s ^= s empties s); a list's items go through a set of them first, a
    # dict's keys do not
    if s is o:
        pys_set_clear(s)
    else:
        set_sym_update(s, o)


def pys_set_ixor_list(s: _rt.Ptr, l: _rt.Ptr) -> None:
    o = pys_set_new(_rt.get(s, "Set.kind"))
    pys_set_update_list(o, l)
    set_sym_update(s, o)


@_rt.unchecked
def pys_set_ixor_dict(s: _rt.Ptr, d: _rt.Ptr) -> None:
    c = pys_rt_khash(_rt.get(d, "Dict.kind"))
    if dict_has_big_keys(d):
        set_dict_big(s, d, c, 2)
        return
    e = 0
    while e < _rt.get(d, "Dict.n"):
        if dict_live(d, e):
            k = _rt.word(_rt.getp(d, "Dict.keys"), e)
            h = dict_key_hash(s, d, e, c)
            if not set_discard(s, k, h):
                set_add(s, k, h)
        e += 1


def pys_set_cmp(a: _rt.Ptr, b: _rt.Ptr, op: int) -> int:
    # a op b for op 0..5 = < <= > >= == != (set_richcompare): subsets and equality
    n = _rt.get(a, "Set.len")
    m = _rt.get(b, "Set.len")
    if op == 0:
        return 1 if n < m and set_subset(a, b) else 0
    if op == 1:
        return 1 if set_subset(a, b) else 0
    if op == 2:
        return 1 if n > m and set_subset(b, a) else 0
    if op == 3:
        return 1 if set_subset(b, a) else 0
    if op == 4:
        return 1 if n == m and set_subset(a, b) else 0
    return 1 if n != m or not set_subset(a, b) else 0


def pys_set_le_list(s: _rt.Ptr, l: _rt.Ptr) -> int:
    # s.issubset(l), s.issuperset(l) and s.isdisjoint(...)
    return 1 if _rt.get(pys_set_and_list(s, l), "Set.len") == _rt.get(s, "Set.len") else 0


@_rt.unchecked
def pys_set_ge_list(s: _rt.Ptr, l: _rt.Ptr) -> int:
    i = 0
    while i < _rt.get(l, "List.len"):
        k = _rt.word(_rt.getp(l, "List.a"), i)
        m = pys_rt_lbig(l, i)
        if not set_has_any(s, k, list_elem_hash(s, k, m), m):
            return 0
        i += 1
    return 1


@_rt.unchecked
def pys_set_isdisjoint(a: _rt.Ptr, b: _rt.Ptr) -> int:
    if a is b:
        return 1 if _rt.get(a, "Set.len") == 0 else 0
    if _rt.get(b, "Set.len") > _rt.get(a, "Set.len"):
        t = a
        a = b
        b = t
    i = 0
    while i <= _rt.get(b, "Set.mask"):
        h = _rt.word(_rt.getp(b, "Set.hs"), i)
        if h != -1 and set_has_any(a, _rt.word(_rt.getp(b, "Set.keys"), i), h, pys_rt_sbig(b, i)):
            return 0
        i += 1
    return 1


@_rt.unchecked
def pys_set_isdisjoint_list(s: _rt.Ptr, l: _rt.Ptr) -> int:
    i = 0
    while i < _rt.get(l, "List.len"):
        k = _rt.word(_rt.getp(l, "List.a"), i)
        m = pys_rt_lbig(l, i)
        if set_has_any(s, k, list_elem_hash(s, k, m), m):
            return 0
        i += 1
    return 1


@_rt.unchecked
def pys_set_next(s: _rt.Ptr, i: int, used: int) -> int:
    # for loops: the slot of the next element from slot i, or -1 at the end, failing like
    # CPython's set iterator when the set changed size meanwhile (used: its len when the loop
    # started)
    if _rt.get(s, "Set.len") != used:
        raise RuntimeError("Set changed size during iteration")
    mask = _rt.get(s, "Set.mask")
    hs = _rt.getp(s, "Set.hs")
    while i <= mask and _rt.word(hs, i) == -1:
        i += 1
    return -1 if i > mask else i


def pys_set_key(s: _rt.Ptr, i: int) -> int:
    return _rt.word(_rt.getp(s, "Set.keys"), i)


@_rt.unchecked
def pys_set_list(s: _rt.Ptr) -> _rt.Ptr:
    # list(s), sorted(s), ...: the elements in the order a loop sees them (an int set's table
    # past 8 slots is atomic; an int past 64 bits: -2**63 and the list's companion of them)
    keys = _rt.getp(s, "Set.keys")
    hs = _rt.getp(s, "Set.hs")
    mask = _rt.get(s, "Set.mask")
    l = pys_list_make(_rt.get(s, "Set.len"), pys_rt_atomic_items(keys))
    items = _rt.getp(l, "List.a")
    n = 0
    i = 0
    while i <= mask:
        if _rt.word(hs, i) != -1:
            m = pys_rt_sbig(s, i)
            if _rt.null(m):
                _rt.put(items, n, _rt.word(keys, i))
            else:
                big_companion(l)
                _rt.put(_rt.getp(l, "List.ids"), n + 1, _rt.addr(m))
                _rt.put(items, n, -9223372036854775807 - 1)
            n += 1
        i += 1
    _rt.set(l, "List.len", n)
    return l
