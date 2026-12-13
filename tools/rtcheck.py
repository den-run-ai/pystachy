"""Differential fuzzing of runtime.py on CPython, against CPython's own str methods and math
(and the dict hash functions against the formulas runtime.c used, on unsigned 64-bit ints).

runtime.py is ordinary Python, so CPython runs it, with tools/rt_cpython/_rt.py standing in for
the compiler's primitives: each pys_* function is called directly and compared with what CPython
computes, on random inputs, with no compilation. Strs are ASCII here (where Pystachy behaves exactly
as CPython) plus UTF-8 text for character classification, case, the width methods and replace("", x); a
Pystachy str is given as its bytes, one character per byte. 64-bit overflow is not tested here
(CPython's ints grow): the differential tests compile the same code and check it.

The format functions get runtime.c's pys_fmt_float (float digits by snprintf, or by Ryu as repr's
without a type or precision) from CPython's own float formatting, which it reproduces.

The memory code (lists, strs, sets and dicts in runtime.c's layouts, and the walks of a value
by its descriptor: repr, == and ordering) runs on a model of the heap that checks each access,
tools/rt_cpython/rt_heap.py, against CPython's own list, str, set, dict, repr and comparisons.

usage: python3 tools/rtcheck.py [N] [SEED] [--runtime FILE] [--only memory|lists|sets|dicts|walks|keys|ints] [--stop]
(N rounds of cases, default 5000; FILE in place of runtime.py; the memory code's checks alone, or
a part of them; --stop: end at the first failure)
"""
import codecs
import copy
import io
import itertools
import math
import operator
import os
import posixpath
import random
import re
import struct
import sys
import unicodedata
import warnings

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "tools", "rt_cpython"), ROOT]
import _rt  # noqa: E402
import rt_heap  # noqa: E402
from src.pystachy_compiler.specs import RTRECORDS  # noqa: E402

# runtime.py's machine memory runs on a model that checks each access (rt_heap.py), with what
# it calls in runtime.c beside it; its @_rt.unchecked functions check their arithmetic
ARGS = sys.argv[1:]
STOP = "--stop" in ARGS  # end at the first failure: for a run that only asks whether there is one
if STOP:
    ARGS.remove("--stop")
RUNTIME = os.path.join(ROOT, "runtime.py")
ONLY = ""
for flag in ("--runtime", "--only"):
    if flag in ARGS:
        at = ARGS.index(flag)
        if at + 1 == len(ARGS):
            sys.exit(f"rtcheck: {flag} needs a value")
        if flag == "--runtime":
            RUNTIME = ARGS[at + 1]
        else:
            ONLY = ARGS[at + 1]
        del ARGS[at : at + 2]
if ONLY not in ("", "memory", "lists", "sets", "dicts", "walks", "keys", "ints"):
    sys.exit("rtcheck: --only takes memory, or lists, sets, dicts, walks, keys or ints for a part of it")
HEAP = rt_heap.Heap(RTRECORDS)
_rt.use(rt_heap.primitives(HEAP))
rt = rt_heap.load(RUNTIME)
C = rt_heap.CSide(HEAP)
C.install(rt)
from unicode_classification_tables import case_flags, case_ignorable, case_map, check as check_unicode_table, flags as unicode_flags  # noqa: E402

rt.pys_unicode_flags = unicode_flags
rt.pys_unicode_case_flags = case_flags
rt.pys_unicode_case_map = case_map
rt.pys_unicode_case_ignorable = case_ignorable

N = int(ARGS[0]) if len(ARGS) > 0 else 5000
R = random.Random(int(ARGS[1]) if len(ARGS) > 1 else 1)
ASCII = "ab AB-+0\t\n\r\x0b\x0c\x1c\x1f_.,lL"
WIDE = "aé€𝄞 "
MAXI = (1 << 63) - 1
fails = 0
cases = 0


def b(s):
    # the Pystachy str of a CPython str: its UTF-8 bytes, one character per byte
    return s.encode("utf-8").decode("latin-1")


def u(s):
    return s.encode("latin-1").decode("utf-8")


def text(alpha=ASCII, n=12):
    if alpha is ASCII and R.randrange(3) == 0:
        alpha = "ab"  # repetitive text: overlapping matches
    return "".join(R.choice(alpha) for _ in range(R.randrange(n + 1)))


def outcome(f, *a):
    HEAP.steps = 0
    try:
        return ("ok", f(*a))
    except rt_heap.Runaway as e:
        # (nothing after it would end either)
        print(f"FAIL {getattr(f, '__name__', 'an operation')}: {e}")
        sys.exit(1)
    except Exception as e:  # the runtime raises CPython's exception types and messages
        return (type(e).__name__, str(e))


def ref(f):
    # CPython's outcome, with the text of its result or message as a Pystachy str
    r = outcome(f)
    return (r[0], b(r[1]) if isinstance(r[1], str) else r[1])


def stop():
    if STOP:
        print(f"{cases} cases, a failure: stopped at the first")
        sys.exit(1)


def same(name, got, want, args):
    global fails, cases
    cases += 1
    if got != want:
        fails += 1
        if fails <= 20:
            print(f"FAIL {name}{args!r}: runtime.py {got!r}, CPython {want!r}")
        stop()


def idx():
    return R.choice([0, 1, 2, -1, -3, 5, 40, -40, MAXI, -MAXI - 1])


class Item:
    """An item of the CPython list that a heap list is compared with: its word, and its identity
    (the object's own), which a list with a companion must keep as CPython's list keeps it.
    An int has no identity before a list with a companion holds it: what a list without one
    gives to another are other items of the same values (fresh)."""
    def __init__(self, value, big=0):
        self.value = value
        self.big = big  # (the address of its Mpz where the word is -2**63 for an int past 64 bits)


def fresh(items):
    return [Item(x.value, x.big) for x in items]


class HeapList:
    def __init__(self, ptr, ref, atomic):
        self.ptr = ptr
        self.ref = ref
        self.atomic = atomic


def list_fault(l, mode, boxes):
    # "" if heap list l is CPython's l.ref and its storage is what runtime.c's List promises
    a = HEAP.of(l.ptr)
    n, cap, items, ids = C.w(a), C.w(a + 8), C.w(a + 16), C.w(a + 24)
    if n != len(l.ref):
        return f"len {n}, CPython's {len(l.ref)}"
    if not n <= cap:
        return f"len {n} past cap {cap}"
    have = HEAP.words(items, n)
    if have != [x.value for x in l.ref]:
        return f"items {have}, CPython's {[x.value for x in l.ref]}"
    if cap == 0:
        if items not in ((C.empty_atomic,) if l.atomic else (C.empty_list, C.empty_inline)):
            return "an emptied list's sentinel is not one of its kind"
    elif items == a + 32:
        if cap != 4 or l.atomic or HEAP.block_of(a).size != 65:
            return "inline items in a list that has none"
    else:
        b = HEAP.block_of(items)
        if b is None or b.base != items or b.size < cap * 8 + 1 or b.kind != ("atomic" if l.atomic else "scan"):
            return f"the item array is not an array of {cap} {'atomic' if l.atomic else 'scanned'} items"
    if cap and any(HEAP.words(items + 8 * n, cap - n)):
        return "a slot past the length is not zero"  # (the collector scans the whole array)
    if ids == 0:
        return "a big item without a companion" if any(x.big for x in l.ref) else ""
    if mode == "plain":
        return "a companion in a program that does not opt in"
    kind = C.w(ids)
    if ids in C.empty_ids.values():
        return "" if cap == 0 and ids == C.empty_identity(kind) else "a companion's sentinel that is not the list's"
    b = HEAP.block_of(ids)
    if b is None or b.base != ids or b.size < (cap + 1) * 8 + 1:
        return f"the companion is not an array of {cap} + 1 words"
    entries = HEAP.words(ids + 8, cap)
    if any(entries[n:]):
        return "a companion's entry past the length is not zero"
    for i in range(n):
        x = l.ref[i]
        if kind & 3 == 3:
            if entries[i] != x.big:
                return f"item {i}'s Mpz is {entries[i]:#x}, not {x.big:#x}"
        elif entries[i] != 0:
            # an identity that was observed: the box is the item's, as the object is CPython's
            if boxes.setdefault(entries[i], x) is not x:
                return f"item {i} has the box of another item"
            if getattr(x, "box", entries[i]) != entries[i]:
                return f"item {i} lost its box"
            x.box = entries[i]
            want = ("big", x.big) if x.big else x.value
            if C.boxes[entries[i]] != want:
                return f"item {i}'s box holds {C.boxes[entries[i]]}, not {want}"
        elif not kind & 4:
            return f"item {i} has no box in a companion that marks none pending"
    return ""


def fuzz_lists():
    # runtime.py's lists against CPython's, an operation at a time: the result or the error,
    # then the list's storage. With a companion, each item's identity too
    global fails, cases
    none = -(1 << 63)
    for mode, atomic in [("plain", False), ("plain", True), ("identity", True), ("big", True)]:
        for _ in range(max(1, N // 25)):
            HEAP.reset()
            C.setup()
            C.opt = int(mode != "plain")
            boxes = {}
            lists = []

            def item():
                return Item(R.choice([0, 0, 1, 2, 3, 7, -1, none, MAXI, R.randrange(-99, 99)]))

            def new(ref):
                n = R.choice([0, 0, 1, 4, 5, len(ref)])
                l = HeapList(rt.pys_list_new_atomic(n) if atomic else rt.pys_list_new(n), [], atomic)
                for x in ref:
                    rt.pys_list_append(l.ptr, x.value)
                    l.ref.append(x)
                lists.append(l)
                return l

            def bound():
                return R.choice([none, none, 0, 1, 2, 3, -1, -2, 5, 9, -9, MAXI, -MAXI])

            def sl(lo, hi, st=None):
                return slice(None if lo == none else lo, None if hi == none else hi, st)

            for _ in range(3):
                new([item() for _ in range(R.choice([0, 1, 3, 4, 5, 9]))])
            for _ in range(60):
                l = R.choice(lists)
                m = R.choice(lists)
                i = R.choice([0, 1, 2, -1, -2, 4, 5, 9, -9, MAXI, none, R.randrange(len(l.ref) + 1), R.randrange(len(l.ref) + 1)])
                lo, hi = bound(), bound()
                st = R.choice([1, 1, 1, 2, -1, -2, 3, 0, none, MAXI, -MAXI])
                k = R.choice([-1, 0, 1, 2, 3, 5, MAXI])
                x = item()
                made = None
                # do the items that this operation copies keep their identities? (a companion holds
                # them: one of identities, kind 1, not the promoting ints', whose copies are fresh)
                def identities(w):
                    ids = C.w(HEAP.of(w.ptr) + 24)
                    return ids != 0 and C.w(ids) & 3 == 1
                kept = identities(l)
                both = kept or identities(m)

                def give(items, keep):
                    return list(items) if keep else fresh(items)
                # (with a companion, more of what makes one and of what leaves an entry pending)
                op = R.choice(("append get set pop del insert extend slice copy clear slice_step set_slice del_slice add imul mul reverse "
                               "reserve from_const" + (" observe observe observe plant plant plant set set forget get_identity get_identity "
                                                       "set_identity append_identity" if mode != "plain" else "")).split())
                if op == "append":
                    got, want = outcome(rt.pys_list_append, l.ptr, x.value), outcome(l.ref.append, x)
                elif op == "get":
                    got, want = outcome(rt.pys_list_get, l.ptr, i), outcome(lambda: l.ref[i].value)
                elif op == "set":
                    def store():
                        l.ref[i] = x
                    got, want = outcome(rt.pys_list_set, l.ptr, i, x.value), outcome(store)
                elif op == "pop":
                    got, want = outcome(rt.pys_list_pop, l.ptr, i), outcome(lambda: l.ref.pop(i).value)
                elif op == "del":
                    def delete():
                        del l.ref[i]
                    got, want = outcome(rt.pys_list_del, l.ptr, i), outcome(delete)
                elif op == "insert":
                    got, want = outcome(rt.pys_list_insert, l.ptr, i, x.value), outcome(l.ref.insert, i, x)
                elif op == "extend":
                    got, want = outcome(rt.pys_list_extend, l.ptr, m.ptr), outcome(l.ref.extend, give(m.ref, both))
                elif op in ("slice", "copy", "slice_step", "add", "mul"):
                    if op == "slice":
                        got, want = outcome(rt.pys_list_slice, l.ptr, lo, hi), outcome(lambda: give(l.ref[sl(lo, hi)], kept))
                    elif op == "copy":
                        got, want = outcome(rt.pys_list_copy, l.ptr), outcome(lambda: give(l.ref, kept))
                    elif op == "slice_step":
                        got, want = outcome(rt.pys_list_slice_step, l.ptr, lo, hi, st), outcome(lambda: give(l.ref[sl(lo, hi, st)], kept))
                    elif op == "add":
                        got, want = outcome(rt.pys_list_add, l.ptr, m.ptr), outcome(lambda: give(l.ref, both) + give(m.ref, both))
                    else:
                        got, want = outcome(rt.pys_list_mul, l.ptr, k), outcome(lambda: l.ref * k if kept or k > 9 or not l.ref else [y for _ in range(k) for y in fresh(l.ref)])
                    if got[0] == "ok" and want[0] == "ok":
                        made = HeapList(got[1], want[1], atomic)
                        got = want = ("ok", None)
                elif op == "clear":
                    got, want = outcome(rt.pys_list_clear, l.ptr), outcome(l.ref.clear)
                elif op == "set_slice":
                    def assign():
                        l.ref[sl(lo, hi, st)] = give(m.ref, both)
                    got, want = outcome(rt.pys_list_set_slice, l.ptr, lo, hi, st, m.ptr), outcome(assign)
                elif op == "del_slice":
                    def remove():
                        del l.ref[sl(lo, hi, st)]
                    got, want = outcome(rt.pys_list_del_slice, l.ptr, lo, hi, st), outcome(remove)
                elif op == "imul":
                    def repeat():
                        if kept or k <= 1 or k > 9:
                            l.ref *= k
                        else:
                            l.ref.extend([y for _ in range(k - 1) for y in fresh(l.ref)])
                    got, want = outcome(rt.pys_list_imul, l.ptr, k), outcome(repeat)
                elif op == "reverse":
                    got, want = outcome(rt.pys_list_reverse, l.ptr), outcome(l.ref.reverse)
                elif op == "reserve":
                    got, want = outcome(rt.pys_list_reserve, l.ptr, R.choice([0, 1, 4, 5, 9, 40])), ("ok", None)
                elif op == "from_const":
                    if not atomic:
                        continue
                    ref = [item() for _ in range(R.choice([0, 1, 5, 9]))]
                    values = HEAP.static([x.value for x in ref], "const")
                    made = HeapList(rt.pys_list_from_const(HEAP.P(values), len(ref)), ref, True)
                    got = want = ("ok", None)
                elif op == "observe":
                    # compiled code asks for a list's identities before it reads one: then the list
                    # has a companion of identities (kind 1), none of them pending, the promoting
                    # ints' one upgraded to integer boxes (list_fault checks each box's value)
                    if mode == "big" and l.ref and R.randrange(3) == 0:
                        # (an emptied list of promoting ints, left with their companion's sentinel)
                        rt.pys_list_clear(l.ptr)
                        l.ref.clear()
                    got, want = outcome(rt.pys_list_identity, l.ptr, 1), ("ok", None)
                    ids = C.w(HEAP.of(l.ptr) + 24)
                    if got == want and (ids == 0 or C.w(ids) & 7 != 1):
                        got = ("ok", "an observed list's companion is not one of identities, all made")
                elif op in ("get_identity", "set_identity", "append_identity"):
                    # an Any value's read of an item (its box), and a store or an append of a box
                    # that compiled code made for the value
                    if mode != "identity":
                        continue
                    if op == "get_identity":
                        got, want = outcome(lambda: rt.pys_list_get_identity(l.ptr, i, 1).addr), outcome(lambda: l.ref[i])
                        if got[0] == "ok" and want[0] == "ok":
                            y = want[1]
                            if boxes.setdefault(got[1], y) is not y or getattr(y, "box", got[1]) != got[1]:
                                got = ("ok", "the box of another item, or another box of the item")
                            else:
                                y.box = got[1]
                                got = ("ok", None)
                            want = ("ok", None)
                    elif op == "set_identity":
                        x.box = C.box(x.value)

                        def store_identity():
                            l.ref[i] = x
                        got, want = outcome(rt.pys_list_set_identity, l.ptr, i, x.value, HEAP.P(x.box), 1), outcome(store_identity)
                    else:
                        x.box = C.box(x.value)
                        got, want = outcome(rt.pys_list_append_identity, l.ptr, x.value, HEAP.P(x.box), 1), outcome(l.ref.append, x)
                elif op == "plant":
                    # an int past 64 bits (its Mpz's address here): stored, appended or inserted
                    if mode != "big":
                        continue
                    x = Item(none, HEAP.new(16, "atomic", "mpz"))
                    how = R.randrange(4)
                    if how == 0:
                        def store_big():
                            l.ref[i] = x
                        got, want = outcome(rt.pys_list_set_big, l.ptr, i, HEAP.P(x.big)), outcome(store_big)
                    elif how == 1:
                        got, want = outcome(rt.pys_list_append_big, l.ptr, HEAP.P(x.big)), outcome(l.ref.append, x)
                    elif how == 2:
                        got, want = outcome(rt.pys_list_insert_big, l.ptr, i, HEAP.P(x.big)), outcome(l.ref.insert, i, x)
                    else:
                        j = R.randrange(-len(l.ref), len(l.ref)) if l.ref else 0
                        if not l.ref:
                            continue
                        got, want = outcome(lambda: rt.pys_list_big_at(l.ptr, j).addr), outcome(lambda: l.ref[j].big)
                else:
                    # the CPython FFI twin's copy back: every item of a list with identities is a new object
                    if mode != "identity":
                        continue
                    got, want = outcome(rt.pys_list_forget_identity, l.ptr), ("ok", None)
                    if C.w(HEAP.of(l.ptr) + 24) != 0:
                        l.ref[:] = fresh(l.ref)
                if made is not None:
                    lists.append(made)
                if got == want:
                    bad = next((f"{w.ref and ''}{e}" for w in lists for e in [list_fault(w, mode, boxes)] if e), "")
                    got = ("ok", None) if not bad else ("storage", bad)
                    want = ("ok", None)
                same(f"list-{mode}-{op}", got, want, (len(l.ref), len(m.ref), i, lo, hi, st, k))
                if got != want:
                    break
                if len(lists) > 6:
                    del lists[R.randrange(len(lists))]


def fuzz_list_search():
    # x in l, l.index, l.count and l.remove against CPython's, and list(range(...)) and list(b):
    # ints and bools by their slots, strs by pys_str_eq, and other items through the comparison
    # that may run an __eq__, which here removes the list's last item at a time of its choosing
    none = -(1 << 63)
    for _ in range(N):
        HEAP.reset()
        C.setup()
        how = R.choice(["i", "b", "s", "x", "companion", "big"])
        C.opt = int(how in ("companion", "big"))
        d = HEAP.as_str(HEAP.new_str({"companion": b"i", "big": b"i", "x": b"O000"}.get(how, how.encode()), 2))
        if how == "s":
            pool = [None, "", "a", "b", "ab", "abc"]
            values = [R.choice(pool) for _ in range(R.randrange(9))]
            x = R.choice(pool)
            words = [0 if v is None else HEAP.new_str(v.encode(), 0) for v in values]
            xw = 0 if x is None else HEAP.new_str(x.encode(), 0)
            l = rt.pys_list_new(len(words))
        else:
            values = [R.randrange(2) if how == "b" else R.choice([0, 1, 2, 3, -1, none, MAXI] + ([1 << 64, -(1 << 70)] if how == "big" else [])) for _ in range(R.randrange(9))]
            x = xw = R.choice([0, 1, 2, 3, -1, none, MAXI, 9])
            if how == "x" and values and R.randrange(3) == 0:
                # (x only last: the __eq__ that finds it may then take it away, as the item it found)
                x = xw = values[-1]
                values = [v for v in values[:-1] if v != x] + [x]
            words = values
            if how == "x":
                # (objects of a class of the program's, here of these ints, whose __eq__ the heap
                # side runs through runtime.c's pys_obj_eq)
                words = [C.new_obj(v) for v in values]
                xw = C.new_obj(x)
            l = (rt.pys_list_new if how == "x" else rt.pys_list_new_atomic)(len(words))
        for w in words:
            if -(1 << 63) <= w < (1 << 63):
                rt.pys_list_append(l, w)
            else:
                # (an int past 64 bits, in the promoting ints' companion: its slot holds -2**63,
                # which no search by slots may take for it)
                rt.pys_list_append_big(l, HEAP.P(C.new_mpz(w)))
        if how == "companion":
            rt.pys_list_identity(l, 1)
        ref = list(values)
        st, en = R.choice([0, 0, 1, -1, -3, 5, -9, MAXI]), R.choice([MAXI, MAXI, 0, 2, -1, -4, 9])
        # the comparison that removes the last item, in both lists: the k-th one made
        # (often the one that finds x: the index it gives is then past the end)
        first = values.index(x) + 1 if x in values else 0
        count = [0, R.choice([0, 0, 1, 2, 3, first, first])]
        heap_count = [0]

        class E:
            def __init__(self, v):
                self.v = v

            def __eq__(self, o):
                count[0] += 1
                if count[0] == count[1] and ref:
                    ref.pop()
                return self.v == o.v

        def on_eq():
            heap_count[0] += 1
            if heap_count[0] == count[1] and C.w(HEAP.of(l)):
                rt.pys_list_pop(l, -1)

        generic = how == "x"
        if generic:
            ref[:] = [E(v) for v in values]
            C.on_eq = on_eq
        q = E(x) if generic else x
        op = R.choice(["find", "index", "count", "remove", "index_as"])
        if op == "find":
            got, want = outcome(rt.pys_list_find, l, xw, d), outcome(lambda: next((i for i in range(len(values)) if i < len(ref) and ref[i] == q), -1))
        elif op == "index":
            got, want = outcome(rt.pys_list_index, l, xw, d, st, en), outcome(ref.index, q, st, en)
        elif op == "index_as":
            ok = R.randrange(2)
            got, want = outcome(rt.pys_list_index_as, l, xw, d, st, en, ok, xw, d), outcome(ref.index, q, st, en) if ok else ("ValueError", "")
        elif op == "count":
            got, want = outcome(rt.pys_list_count, l, xw, d), outcome(ref.count, q)
        else:
            got, want = outcome(rt.pys_list_remove, l, xw, d), outcome(ref.remove, q)
        if got[0] == want[0] == "ValueError" and op != "remove":
            want = got  # (the text of x in the message is repr's, which is runtime.c's still)
        if got == want:
            a = HEAP.of(l)
            have = HEAP.words(C.w(a + 16), C.w(a))
            left = [w.v if generic else w for w in ref]
            if generic:
                have = [C.objs[w] for w in have]
            if how == "big":
                have = [C.mpz_value(rt.pys_list_big_at(l, i).addr) if rt.pys_list_big_at(l, i).addr else w for i, w in enumerate(have)]
            if how == "s":
                have = [None if w == 0 else C.text(w) for w in have]
            if have != left:
                got = ("storage", f"items {have}, CPython's {left}")
        same(f"list-{op}-{how}", got, want, (values, x, st, en, count[1]))
        # list(range(a, b, s)) and list(b)
        a, b, step = R.choice([0, 1, -3, 7, MAXI - 2, none]), R.choice([0, 5, -9, 12, MAXI, none + 3]), R.choice([1, 1, 2, -1, -3, 0, MAXI, none])
        want = outcome(lambda: list(range(a, b, step)) if len(range(a, b, step)) < 1000 else 1 / 0)
        if want[0] != "ZeroDivisionError":
            got = outcome(rt.pys_range_list, a, b, step)
            if got[0] == "ok":
                p = HEAP.of(got[1])
                block = HEAP.block_of(C.w(p + 16))
                got = ("ok", HEAP.words(C.w(p + 16), C.w(p))) if C.w(p + 8) == 0 or block.kind == "atomic" else ("storage", "a scanned array")
            same("range-list", got, want, (a, b, step))
        data = bytes(R.randrange(256) for _ in range(R.randrange(40)))
        got = outcome(rt.pys_bytes_list, HEAP.as_str(HEAP.new_str(data, 0)))
        if got[0] == "ok":
            p = HEAP.of(got[1])
            got = ("ok", HEAP.words(C.w(p + 16), C.w(p)))
        same("bytes-list", got, ("ok", list(data)), (data,))


class Key:
    """An element whose hash and equality are the program's: hv picks its probes (equal hashes
    collide) and == compares v. hook, where one is set, runs at each comparison: an __eq__
    that changes a set while a lookup of it is under way."""
    hook = None

    def __init__(self, hv, v):
        self.hv, self.v = hv, v

    def __hash__(self):
        return self.hv

    def __eq__(self, other):
        if Key.hook is not None:
            Key.hook()
        return self.v == other.v

    def __repr__(self):
        return f"Key({self.hv}, {self.v})"


class HeapSet:
    def __init__(self, ptr, ref, exact):
        self.ptr = ptr
        self.ref = ref
        self.exact = exact  # its table is CPython's, slot for slot: the elements come in its order


def set_table(s, mode):
    # (heap set s's elements in the order of their slots, as CPython values; what its storage
    # breaks of runtime.c's Set, or "")
    none = -(1 << 63)
    a = HEAP.of(s.ptr)
    n, kind, fill, mask, keys, hs, kb = C.w(a), C.w(a + 8), C.w(a + 16), C.w(a + 24), C.w(a + 40), C.w(a + 48), C.w(a + 56)
    size = mask + 1
    if size < 8 or size & mask:
        return [], f"a table of {size} slots"
    ints = mode in ("int", "big")
    for name, at, want in (("keys", keys, "atomic" if ints and size > 8 else "scan"), ("hs", hs, "atomic"), ("kb", kb, "scan")):
        if name == "kb" and at == 0:
            continue
        b = HEAP.block_of(at)
        if b is None or b.base != at or b.size < size * 8 + 1 or b.kind != want:
            return [], f"{name} is not an array of {size} {want} words"
    if kb and mode != "big":
        return [], "Mpz words in a set that holds no int past 64 bits"
    out = []
    dummies = 0
    for j in range(size):
        h, k = C.w(hs + 8 * j), C.w(keys + 8 * j)
        m = C.w(kb + 8 * j) if kb else 0
        if h == -1:
            if k not in (0, 1) or m:
                return [], f"slot {j} holds no element, and key {k} or an Mpz"
            dummies += k
            continue
        if m:
            v = C.mpz_value(m)
            if k != (none + 1 if h == -4 else none):
                return [], f"slot {j} has an Mpz and not its sentinel"
        else:
            v = C.element(k, kind)
        want = rt.str_key_hash(k) if mode == "str" else hash(v)
        if h != want:
            return [], f"slot {j} keeps hash {h} of an element whose hash is {want}"
        out.append(v)
    if len(out) != n or fill != n + dummies:
        return out, f"len {n} and fill {fill} of {len(out)} elements and {dummies} dummies"
    if fill * 5 >= mask * 3:
        return out, f"{fill} of {size} slots are used: a table that insertions would have rebuilt"
    return out, ""


def set_dict(mode, keys, ktag):
    # a Dict of runtime.c's with these keys in order (None: a hole), as much of one as the sets
    # read; ktag: its keys are hashed by CPython's hash, which its table keeps
    none = -(1 << 63)
    n = max(len(keys), 1)
    d = HEAP.new(96, "scan", "dict")
    ka = HEAP.new(8 * n, "scan" if mode == "str" else "atomic", "dict keys")
    ha = HEAP.new(8 * n, "atomic", "dict hs")
    kb = 0
    kind = 1 if mode == "str" else 0
    if ktag:
        kind = 3 if mode == "str" else HEAP.new_str(b"!i", 0) | 2
    live = 0
    for e, k in enumerate(keys):
        if k is None:
            C.put(ha + 8 * e, -1 if ktag else 0)
            continue
        live += 1
        if mode == "str":
            w = HEAP.new_str(k.encode(), 0)
            h = rt.str_key_hash(w)
        elif none <= k <= MAXI:
            w = k
            h = hash(k) if ktag else rt.pys_hash_int(k) or 1
        else:
            w = none
            if not kb:
                kb = HEAP.new(8 * n, "scan", "dict kb")
            C.put(kb + 8 * e, C.new_mpz(k))
            h = hash(k) if ktag else rt.pys_hash_int(hash(k)) or 1
        C.put(ka + 8 * e, w)
        C.put(ha + 8 * e, h)
    for at, v in ((0, live), (8, kind), (16, len(keys)), (24, 8), (32, ka), (48, ha), (88, kb)):
        C.put(d + at, v)
    C.dicts[d] = {k for k in keys if k is not None}
    return HEAP.P(d)


def fuzz_sets():
    # runtime.py's sets against CPython's, an operation at a time: the result or the error, then
    # the table. Of ints, of ints past 64 bits and of objects with a __hash__ of their own, the
    # table is CPython's slot for slot, since the hashes are: the elements come in CPython's
    # order. A str's hash is not CPython's, so a set of strs is compared as a set. An __eq__
    # that changes a set during a lookup has no CPython to compare with here (the suite's
    # programs do that): the storage must stay sound
    global fails, cases
    none = -(1 << 63)
    prime = (1 << 61) - 1
    # (each round goes through every mode, so that a fault of any mode shows in the first rounds)
    for round in range(max(1, N // 25)):
        for mode in ("int", "str", "obj", "big"):
            HEAP.reset()
            C.setup()
            C.opt = int(mode == "big")
            Key.hook = None
            # (objects of a class that defines __hash__ and __eq__: H, hashed and compared by the
            # program's methods, here Key's)
            kind = {"int": 0, "big": 0, "str": 1}.get(mode) if mode != "obj" else HEAP.new_str(b"H000", 0)
            sets = []
            if mode == "obj":
                pool = [Key(hv, v) for hv in (0, 0, 1, 8, 16, 17, -2, 1 << 40) for v in range(4)]
                for x in pool:
                    x.addr = C.new_obj(x)
            elif mode == "str":
                pool = ["", "a", "b", "ab", "ba", "abc"] + [chr(97 + i % 26) * (1 + i // 26) for i in range(60)]
            else:
                pool = [0, 1, 2, 3, -1, -2, 7, 8, 9, 15, 16, 24, 32, prime - 1, prime, prime + 1, MAXI, none, none + 1, -prime, -prime - 4] + list(range(40, 100))
                if mode == "big":
                    pool += [1 << 63, -(1 << 63) - 1, 1 << 64, (1 << 70) + 3, 4 - (1 << 64), 8 * prime + 12, -(1 << 63) - 4, prime << 3]
            grow = R.randrange(4) == 0  # (some rounds fill their tables past the small ones)

            def elem():
                return R.choice(pool) if grow or mode == "obj" else R.choice(pool[: 12 + R.randrange(12)])

            def word(x):
                # element x as the runtime takes it: its word, and its Mpz where it is past 64 bits
                if mode == "str":
                    return HEAP.new_str(x.encode(), 0), _rt.nil()
                if mode == "obj":
                    return x.addr, _rt.nil()
                if none <= x <= MAXI:
                    return x, _rt.nil()
                return 0, HEAP.P(C.new_mpz(x))

            def call(name, s, x):
                # s.add(x), x in s, s.discard(x), s.remove(x)
                w, m = word(x)
                if mode == "big":
                    return outcome(getattr(rt, "pys_set_big_" + name), s.ptr, w, m)
                return outcome(getattr(rt, "pys_set_" + name), s.ptr, w)

            def new(ref, exact=True):
                s = HeapSet(rt.pys_set_new(kind), set(), exact and mode != "str")
                for x in ref:
                    call("add", s, x)
                    s.ref.add(x)
                sets.append(s)
                return s

            def heap_list(xs):
                l = rt.pys_list_new(len(xs)) if mode in ("str", "obj") else rt.pys_list_new_atomic(len(xs))
                for x in xs:
                    w, m = word(x)
                    if m.addr:
                        rt.pys_list_append_big(l, m)
                    else:
                        rt.pys_list_append(l, w)
                return l

            def values(l):
                # the elements of heap list l, as CPython values
                a = HEAP.of(l)
                out = []
                for i, w in enumerate(HEAP.words(C.w(a + 16), C.w(a))):
                    m = rt.pys_rt_lbig(l, i).addr
                    out.append(C.mpz_value(m) if m else C.element(w, kind))
                return out

            def sound(s, after):
                # is heap set s CPython's s.ref, in its order where its table is CPython's?
                global fails, cases
                have, fault = set_table(s, mode)
                cases += 1
                if fault == "" and (have != list(s.ref) if s.exact else len(have) != len(s.ref) or set(have) != s.ref):
                    fault = f"elements {have[:12]}, CPython's {list(s.ref)[:12]}"
                if fault != "":
                    fails += 1
                    stop()
                    if fails <= 20:
                        print(f"FAIL set after {after} ({mode}): {fault}")
                return fault == ""

            if mode == "int" and round == 0:
                # a probe's ten adjacent slots: 193 starts at slot 1 of 32, where 1 to 9 are, and
                # takes the tenth, before 11's; one slot less, and its next probe is slot 12
                s = new(list(range(1, 10)) + [11, 193])
                same("set-has-run", call("has", s, 193), ("ok", 1), ())
                if not sound(s, "a run of nine"):
                    return
            if mode == "big" and round == 0:
                # an element past 64 bits whose hash is -2**63's (-4): its slot holds the other
                # sentinel, and a list of the set's elements holds -2**63 for it all the same
                s = new([4 - (1 << 64), 7])
                same("set-list-sentinel", outcome(lambda: values(rt.pys_set_list(s.ptr))), ("ok", set_table(s, mode)[0]), ())
            for _ in range(3):
                new([elem() for _ in range(R.choice([0, 1, 3, 5, 9, 30]))])
            for _ in range(60):
                a = R.choice(sets)
                b = R.choice(sets)
                x = elem()
                xs = [elem() for _ in range(R.choice([0, 1, 2, 5, 12, 40]))]
                made = None
                hooked = False
                if mode == "obj" and R.randrange(3) == 0:
                    # the program's __eq__, at one of the next comparisons: it changes a or b
                    count = [R.randrange(1, 4)]
                    victim = R.choice([a, b])
                    change = R.choice(["add", "discard", "clear", "grow"])
                    extra = [elem() for _ in range(12)]

                    def hook():
                        nonlocal hooked
                        count[0] -= 1
                        if count[0] == 0:
                            Key.hook = None
                            hooked = True
                            if change == "clear":
                                rt.pys_set_clear(victim.ptr)
                            elif change == "grow":
                                for e in extra:
                                    rt.pys_set_add(victim.ptr, e.addr)
                            else:
                                getattr(rt, "pys_set_" + change)(victim.ptr, extra[0].addr)
                    Key.hook = hook
                op = R.choice(("add add add has has discard remove pop clear copy update update_list or and and_list iand isub isub_list sub "
                               "sub_list xor xor_list ixor ixor_list cmp le_list ge_list isdisjoint isdisjoint_list iterate list union "
                               "slot_del" + (" update_dict sub_dict xor_dict ixor_dict" if mode != "obj" else "")).split())
                dkeys = []
                for k in [R.choice([None, elem()]) for _ in range(R.choice([0, 1, 3, 8, 30]))] if op.endswith("_dict") else []:
                    dkeys.append(k if k is None or k not in dkeys else None)  # (a dict has each key once)
                dref = dict.fromkeys(k for k in dkeys if k is not None)
                d = set_dict(mode, dkeys, R.randrange(2) == 1) if op.endswith("_dict") else None
                both = a.exact and b.exact
                if op in ("add", "discard", "remove"):
                    got, want = call(op, a, x), outcome(getattr(a.ref, op), x)
                elif op == "has":
                    got, want = call("has", a, x), ("ok", int(x in a.ref))
                elif op == "pop":
                    def pop():
                        # (a set of ints past 64 bits: pys_set_big_pop, whose result is a promoting int's two words)
                        if mode != "big":
                            return C.element(rt.pys_set_pop(a.ptr), kind)
                        k, m = rt.pys_set_big_pop(a.ptr)
                        return C.mpz_value(m.addr) if m.addr else k
                    got = outcome(pop)
                    if a.exact or got[0] != "ok":
                        want = outcome(a.ref.pop)
                    else:
                        want = ("ok", got[1]) if got[1] in a.ref else ("missing", None)
                        a.ref.discard(got[1])
                elif op == "clear":
                    got, want = outcome(rt.pys_set_clear, a.ptr), outcome(a.ref.clear)
                elif op == "copy":
                    made = HeapSet(rt.pys_set_copy(a.ptr), a.ref.copy(), a.exact)
                    got = want = ("ok", None)
                elif op == "update":
                    got, want = outcome(rt.pys_set_update, a.ptr, b.ptr), outcome(a.ref.update, b.ref)
                    a.exact = both
                elif op == "update_list":
                    got, want = outcome(rt.pys_set_update_list, a.ptr, heap_list(xs)), outcome(a.ref.update, xs)
                elif op == "update_dict":
                    got, want = outcome(rt.pys_set_update_dict, a.ptr, d), outcome(a.ref.update, dref)
                elif op == "union":
                    r = rt.pys_set_copy(a.ptr)
                    rt.pys_set_union_more(r, a.ptr, b.ptr)
                    made = HeapSet(r, a.ref.union(b.ref), both)
                    got = want = ("ok", None)
                elif op in ("or", "and", "sub", "xor"):
                    f = {"or": set.__or__, "and": set.__and__, "sub": set.__sub__, "xor": set.__xor__}[op]
                    made = HeapSet(getattr(rt, "pys_set_" + op)(a.ptr, b.ptr), f(a.ref, b.ref), both)
                    got = want = ("ok", None)
                elif op in ("and_list", "sub_list", "xor_list"):
                    f = {"and_list": a.ref.intersection, "sub_list": a.ref.difference, "xor_list": a.ref.symmetric_difference}[op]
                    made = HeapSet(getattr(rt, "pys_set_" + op)(a.ptr, heap_list(xs)), f(xs), a.exact)
                    got = want = ("ok", None)
                elif op in ("sub_dict", "xor_dict"):
                    f = a.ref.difference if op == "sub_dict" else a.ref.symmetric_difference
                    made = HeapSet(getattr(rt, "pys_set_" + op)(a.ptr, d), f(dref), a.exact)
                    got = want = ("ok", None)
                elif op == "iand":
                    def iand():
                        a.ref &= b.ref
                    got, want = outcome(lambda: rt.pys_set_assign(a.ptr, rt.pys_set_and(a.ptr, b.ptr))), outcome(iand)
                    a.exact = both
                elif op == "isub":
                    def isub():
                        a.ref -= b.ref
                    got, want = outcome(rt.pys_set_isub, a.ptr, b.ptr), outcome(isub)
                    a.exact = both
                elif op == "ixor":
                    def ixor():
                        a.ref ^= b.ref
                    got, want = outcome(rt.pys_set_ixor, a.ptr, b.ptr), outcome(ixor)
                    a.exact = both
                elif op in ("isub_list", "ixor_list"):
                    f = a.ref.difference_update if op == "isub_list" else a.ref.symmetric_difference_update
                    got, want = outcome(getattr(rt, "pys_set_" + op), a.ptr, heap_list(xs)), outcome(f, xs)
                elif op == "ixor_dict":
                    got, want = outcome(rt.pys_set_ixor_dict, a.ptr, d), outcome(a.ref.symmetric_difference_update, dref)
                elif op == "cmp":
                    k = R.randrange(6)
                    f = [set.__lt__, set.__le__, set.__gt__, set.__ge__, set.__eq__, set.__ne__][k]
                    got, want = outcome(rt.pys_set_cmp, a.ptr, b.ptr, k), ("ok", int(f(a.ref, b.ref)))
                elif op in ("le_list", "ge_list", "isdisjoint_list"):
                    f = {"le_list": a.ref.issubset, "ge_list": a.ref.issuperset, "isdisjoint_list": a.ref.isdisjoint}[op]
                    got, want = outcome(getattr(rt, "pys_set_" + op), a.ptr, heap_list(xs)), ("ok", int(f(xs)))
                elif op == "isdisjoint":
                    got, want = outcome(rt.pys_set_isdisjoint, a.ptr, b.ptr), ("ok", int(a.ref.isdisjoint(b.ref)))
                elif op == "iterate":
                    # a for loop's calls, and one that finds the set another size
                    def loop():
                        out = []
                        used = C.w(HEAP.of(a.ptr))
                        j = rt.pys_set_next(a.ptr, 0, used)
                        while j >= 0:
                            m = rt.pys_set_big_key(a.ptr, j).addr
                            out.append(C.mpz_value(m) if m else C.element(rt.pys_set_key(a.ptr, j), kind))
                            j = rt.pys_set_next(a.ptr, j + 1, used)
                        return out
                    got, want = outcome(loop), ("ok", set_table(a, mode)[0])
                    same("set-next-changed", outcome(rt.pys_set_next, a.ptr, 0, len(a.ref) + 1), ("RuntimeError", "Set changed size during iteration"), (mode,))
                elif op == "list":
                    got, want = outcome(lambda: values(rt.pys_set_list(a.ptr))), ("ok", set_table(a, mode)[0])
                else:
                    live = [j for j in range(C.w(HEAP.of(a.ptr) + 24) + 1) if C.w(C.w(HEAP.of(a.ptr) + 48) + 8 * j) != -1]
                    if not live:
                        continue
                    j = R.choice(live)
                    m = rt.pys_rt_sbig(a.ptr, j).addr
                    gone = C.mpz_value(m) if m else C.element(C.w(C.w(HEAP.of(a.ptr) + 40) + 8 * j), kind)
                    got, want = outcome(rt.pys_set_slot_del, a.ptr, j), outcome(a.ref.remove, gone)
                Key.hook = None
                if made is not None:
                    sets.append(made)
                if hooked:
                    # no CPython outcome to compare with: no fault, and the tables stay sound
                    cases += 1
                    if got[0] not in ("ok", "KeyError"):
                        fails += 1
                        stop()
                        print(f"FAIL set {op} ({mode}), with an __eq__ that changes a set: {got}")
                    for s in sets:
                        s.ref = set(set_table(s, mode)[0])
                        s.exact = False
                    got = want
                same(f"set-{op}", got, want, (mode, x if op in ("add", "has", "discard", "remove") else len(xs)))
                for s in (a, b, made):
                    if s is not None and not sound(s, op):
                        return


class HeapDict:
    def __init__(self, ptr, ref):
        self.ptr = ptr
        self.ref = ref


def dict_table(d, mode):
    # (heap dict d's items in the order of its entries, as CPython values; what its storage
    # breaks of runtime.c's Dict, or "")
    none = -(1 << 63)
    a = HEAP.of(d.ptr)
    count, kind, n, size, keys, vals, hs, idx, cut, vatomic, vb, kb = [C.w(a + 8 * j) for j in range(12)]
    if size == 0:
        return [], "a dict without a table that has entries or arrays" if any((count, n, cut, keys, vals, hs, idx, vb, kb)) else ""
    if size < 8 or size & (size - 1):
        return [], f"a table of size {size}"
    u = size * 2 // 3
    slots = size if kind & 2 else size * 2
    ints = mode in ("int", "big")
    for name, at, room, want in (("keys", keys, u * 8, "atomic" if ints else "scan"), ("vals", vals, u * 8, "atomic" if vatomic else "scan"),
                                 ("hs", hs, u * 8, "atomic"), ("idx", idx, slots * 4, "atomic"), ("vb", vb, u * 8, "scan"), ("kb", kb, u * 8, "scan")):
        if name in ("vb", "kb") and at == 0:
            continue
        b = HEAP.block_of(at)
        if b is None or b.base != at or b.size < room + 1 or b.kind != want:
            return [], f"{name} is not an array of {room} {want} bytes"
    if (vb or kb) and mode != "big":
        return [], "Mpz words in a dict that holds no int past 64 bits"
    if n + cut > u:
        return [], f"{n} entries and {cut} cut off in a table of {u}"
    where = {}
    for i in range(slots):
        e = C.i32(idx + 4 * i)
        if e < -1 or e > n or e - 1 in where:
            return [], f"idx slot {i} holds {e}: past the {n} entries, or an entry that another slot has"
        if e > 0:
            where[e - 1] = i
    out = []
    for e in range(u):
        k, v, h = C.w(keys + 8 * e), C.w(vals + 8 * e), C.w(hs + 8 * e)
        km = C.w(kb + 8 * e) if kb else 0
        vm = C.w(vb + 8 * e) if vb else 0
        if e >= n or (h == -1 if kind & 2 else h == 0 and k == 0):
            # a hole, or past the last entry (where popitem leaves its hole's hash): nothing the
            # collector would keep, and no idx slot
            if k or v or km or vm or (e >= n and h not in (0, -1 if kind & 2 else 0)) or e in where:
                return [], f"entry {e}, a hole or past the last, is not empty"
            continue
        if e not in where:
            return [], f"entry {e} is in no idx slot"
        if km and k != none or vm and v != none:
            return [], f"entry {e} has an Mpz and not its sentinel"
        key = C.mpz_value(km) if km else C.element(k, kind)
        want = rt.str_key_hash(k) if mode in ("str", "str!") else hash(key) if kind & 2 else rt.int_key_hash(hash(key) if km else k)
        if h != want:
            return [], f"entry {e} keeps hash {h} of a key whose hash is {want}"
        i, p, steps = h & (slots - 1), h & ((1 << 64) - 1), 0
        while C.i32(idx + 4 * i) != e + 1:
            if C.i32(idx + 4 * i) == 0 or steps > slots * 70:
                return [], f"entry {e} is not on the probes of its hash"
            p >>= 5
            i = (i * 5 + p + 1) & (slots - 1)
            steps += 1
        out.append((key, C.mpz_value(vm) if vm else v))
    if len(out) != count:
        return out, f"len {count} of {len(out)} live entries"
    return out, ""


def fuzz_dyn_sets():
    # runtime.py's operations on Any values that are sets and frozensets (sets of Any values, whose
    # elements are boxes of ints and strs) against CPython's: truth, len(), == and !=, the orderings
    # (subsets and supersets, of either kind), hash() (a frozenset's, of CPython's hashes of its
    # elements where they are ints; a set's TypeError) and `in`, where a set is looked up in a set
    # of Any values as the frozenset of its elements
    global fails, cases
    for round in range(max(1, N // 10)):
        HEAP.reset()
        C.setup()
        any_desc = HEAP.new_str(b"A", 0)
        strs = round % 3 == 0  # (strs too: a str's hash is not CPython's, so then no hash is compared)
        pool = [0, 1, 2, 3, -1, 7, 8, 16, (1 << 61) - 1] + (["", "a", "b", "ab"] if strs else [])

        def box(x):
            if isinstance(x, str):
                return C.new_box("str", HEAP.new_str(x.encode(), 0))
            if isinstance(x, frozenset):
                return any_set(x, True)
            return C.new_box("int", x)

        def any_set(xs, frozen):
            s = rt.pys_set_new(any_desc)
            for x in xs:
                rt.pys_set_add(s, HEAP.of(box(x)))
            return C.new_box("frozenset" if frozen else "set", HEAP.of(s))

        def pick():
            return {R.choice(pool) for _ in range(R.randrange(5))}

        def py(xs, frozen):
            return frozenset(xs) if frozen else set(xs)

        def show(xs, frozen):
            return ("frozenset" if frozen else "set") + repr(sorted(xs, key=repr))

        a, b = pick(), pick()
        if R.randrange(3) == 0:
            b = set(a)  # (equal sets, as often as not of the other kind)
        fa, fb = R.randrange(2) == 1, R.randrange(2) == 1
        x, y = any_set(a, fa), any_set(b, fb)
        pa, pb = py(a, fa), py(b, fb)
        args = (show(a, fa), show(b, fb))
        same("Any truth", outcome(rt.pys_dyn_truth, x), ("ok", int(bool(pa))), args[:1])
        same("Any len", outcome(rt.pys_dyn_len, x), ("ok", len(pa)), args[:1])
        same("Any ==", outcome(rt.pys_dyn_eq, x, y), ("ok", int(pa == pb)), args)
        same("Any !=", outcome(rt.pys_dyn_ne, x, y), ("ok", int(pa != pb)), args)
        for op, f in enumerate((lambda: pa < pb, lambda: pa <= pb, lambda: pa > pb, lambda: pa >= pb)):
            same("Any " + ("<", "<=", ">", ">=")[op], outcome(rt.pys_dyn_cmp, x, y, op), ("ok", int(f())), args)
        want = ref(lambda: hash(pa))
        got = outcome(rt.pys_dyn_hash, x)
        if want[0] == "TypeError":
            same("Any hash of a set", got, ("TypeError", "unhashable type: 'set'"), args[:1])
        elif strs:
            same("Any hash of equal frozensets", got == outcome(rt.pys_dyn_hash, any_set(set(a), True)), True, args[:1])
        else:
            same("Any hash", got, want, args[:1])
        k = R.choice(pool)
        same("Any in", outcome(rt.pys_dyn_contains, x, box(k)), ("ok", int(k in pa)), args[:1] + (k,))
        # a set's methods by an Any value of another kind: a list, a tuple, a dict or a str, or a set
        other = R.choice([list(b), tuple(b), dict.fromkeys(b, 0), "ab" if strs else [], set(b), frozenset(b)])
        o = any_box(other, any_desc)
        def py_set(xs):
            return set(xs)
        for name, f, fn in (("update", rt.pys_set_update_dyn, lambda p: p.update(other) or p),
                            ("-=", rt.pys_set_isub_dyn, lambda p: p.difference_update(other) or p),
                            ("^=", rt.pys_set_ixor_dyn, lambda p: p.symmetric_difference_update(other) or p)):
            sx = any_set(a, False)
            r = outcome(lambda: (f(HEAP.P(C.w(HEAP.of(sx) + 8)), o), sorted(map(repr, any_value(sx))))[1])
            same("Any set " + name + " by " + type(other).__name__, r, ("ok", sorted(map(repr, fn(py_set(a))))), (show(a, False), other))
        for name, f, fn in (("&", rt.pys_set_and_dyn, lambda p: p.intersection(other)), ("-", rt.pys_set_sub_dyn, lambda p: p.difference(other)),
                            ("^", rt.pys_set_xor_dyn, lambda p: p.symmetric_difference(other))):
            if name == "-" and isinstance(other, dict):
                continue  # (s - d asks runtime.c whether d lacks each element, which the model answers only for its own dicts)
            sx = any_set(a, False)
            r = outcome(lambda: sorted(map(repr, any_value(C.new_box("set", HEAP.of(f(HEAP.P(C.w(HEAP.of(sx) + 8)), o)))))))
            same("Any set " + name + " by " + type(other).__name__, r, ("ok", sorted(map(repr, fn(py_set(a))))), (show(a, False), other))
        for name, f, fn in (("<=", rt.pys_set_le_dyn, lambda p: p.issubset(other)), (">=", rt.pys_set_ge_dyn, lambda p: p.issuperset(other)),
                            ("isdisjoint", rt.pys_set_isdisjoint_dyn, lambda p: p.isdisjoint(other))):
            sx = any_set(a, False)
            same("Any set " + name + " by " + type(other).__name__, outcome(f, HEAP.P(C.w(HEAP.of(sx) + 8)), o), ("ok", int(fn(py_set(a)))), (show(a, False), other))
        fz = outcome(lambda: sorted(map(repr, any_value(C.new_box("frozenset", HEAP.of(rt.pys_set_frozen_dyn(o, any_desc)))))))
        same("Any frozenset()", fz, ("ok", sorted(map(repr, frozenset(other)))), (other,))
        # a set of frozensets, looked up by a set of the same elements and by a frozenset
        inner = frozenset(pick())
        outer = {inner, frozenset(pick())}
        o = any_set(outer, R.randrange(2) == 1)
        q = pick() if R.randrange(2) else set(inner)
        for frozen in (False, True):
            same("Any set in a set of frozensets", outcome(rt.pys_dyn_contains, o, any_set(q, frozen)), ("ok", int(frozenset(q) in outer)),
                 (show(inner, True), show(q, frozen)))


def check_wide_dict_probes():
    # All keys hash to 1. A boxed int must follow the same probe chain as a typed int,
    # even for a hit beyond a deletion or a miss at the end of the chain.
    global cases, fails
    HEAP.reset()
    C.setup()
    C.opt = 1
    keys = [(i + 5) * ((1 << 61) - 1) + 1 for i in range(33)]
    for kind in (0, HEAP.new_str(b"!i", 0) | 2):
        d = rt.pys_dict_new(kind, 0)
        for k in keys[:-1]:
            rt.pys_dict_big_put(d, 0, HEAP.P(C.new_mpz(k)))
        rt.pys_dict_big_del(d, 0, HEAP.P(C.new_mpz(keys[1])))
        for k, want in ((keys[-2], 31), (keys[1], -1), (keys[-1], -1)):
            C.probes = 0
            direct = rt.pys_dict_big_find(d, 0, HEAP.P(C.new_mpz(k)))
            probes = C.probes
            C.probes = 0
            boxed = rt.pys_dict_int_find_any(d, C.dyn_box(k))
            cases += 1
            if direct != want or boxed != want or probes == 0 or C.probes != probes:
                fails += 1
                print(f"FAIL wide int {k} (kind {kind}): expected entry {want}, "
                      f"typed {direct} in {probes} probes, boxed {boxed} in {C.probes}")
                stop()


def fuzz_int_find_any():
    # runtime.py's lookups of an Any value in a set of ints and in dicts of int keys, one that
    # keeps CPython's hashes (!i, a dynamic program's) and one of native keys (0, a typed
    # dict[int, ...], which looks up the few ints of the value's hash, #2060), against CPython's
    # `in`: ints (past 64 bits too, every other round), bools, floats and values that no int
    # equals, a set among them, which a set looks up as a frozenset and a dict cannot hash. What a
    # lookup finds holds the int equal to the query; an object's __eq__, which may change the
    # table, is the suite's (tests/programs/numbers/python_int_any_table_callbacks.py,
    # tests/programs/inference/object_dict_int_key*.py)
    global fails, cases
    none = -(1 << 63)
    prime = (1 << 61) - 1
    for round in range(max(1, N // 25)):
        HEAP.reset()
        C.setup()
        C.opt = round % 2
        any_desc = HEAP.new_str(b"A", 0)
        pool = [0, 1, -1, -2, 7, 8, 16, prime - 1, prime, prime + 1, MAXI, none, none + 1, -prime] + list(range(40, 80))
        if C.opt:
            pool += [1 << 63, -(1 << 63) - 1, 1 << 64, (1 << 70) + 3, 4 - (1 << 64), 8 * prime + 12, prime << 3, 1 << 80]
        keys = R.sample(pool, R.choice([0, 1, 3, 5, 9, 30, len(pool)]))
        s = rt.pys_set_new(0)
        d = rt.pys_dict_new(HEAP.new_str(b"!i", 0) | 2, 0)
        dn = rt.pys_dict_new(0, 0)
        for i, k in enumerate(keys):
            w, m = (k, _rt.nil()) if none <= k <= MAXI else (0, HEAP.P(C.new_mpz(k)))
            rt.pys_set_big_add(s, w, m)
            for t in (d, dn):
                if m.addr:
                    rt.pys_dict_entry_set_big(t, rt.pys_dict_big_put(t, w, m), i, _rt.nil())
                else:
                    rt.pys_dict_set_big(t, w, i, _rt.nil())
        # the native dict loses some keys and gains them again at its end, as holes and in an
        # order of its own
        gone = R.sample(keys, len(keys) // 3)
        for k in gone:
            w, m = (k, _rt.nil()) if none <= k <= MAXI else (0, HEAP.P(C.new_mpz(k)))
            rt.pys_dict_big_del(dn, w, m)
        nkeys = [k for k in keys if k not in gone] + gone[::2]
        for k in gone[::2]:
            w, m = (k, _rt.nil()) if none <= k <= MAXI else (0, HEAP.P(C.new_mpz(k)))
            if m.addr:
                rt.pys_dict_entry_set_big(dn, rt.pys_dict_big_put(dn, w, m), keys.index(k), _rt.nil())
            else:
                rt.pys_dict_set_big(dn, w, keys.index(k), _rt.nil())

        def in_set(box):
            j = rt.pys_set_int_find_any(s, box)
            if j < 0:
                return None
            m = rt.pys_rt_sbig(s, j).addr
            return C.mpz_value(m) if m else C.w(C.w(HEAP.of(s) + 40) + 8 * j)

        def in_dict(box, d=d):
            e = rt.pys_dict_int_find_any(d, box)
            if e < 0:
                return None
            m = rt.pys_dict_big_key(d, e).addr
            return (C.mpz_value(m) if m else rt.pys_dict_key(d, e), rt.pys_dict_val(d, e))

        for _ in range(40):
            x = R.choice(keys) if keys and R.randrange(2) else R.choice(pool)  # (half of them hit)
            q = R.choice([x, x, float(x), True, False, None, "1", 0.5, -0.0, float("nan"), float("inf"), frozenset([x]), {x}])
            box = any_box(q, any_desc)
            k = next((k for k in keys if k == q), None)  # (the key CPython's lookup finds)
            same("Any query of a set of ints", outcome(in_set, box), ("ok", k), (len(keys), q))
            want = ("TypeError", "unhashable type: 'set'") if isinstance(q, set) else ("ok", None if k is None else (k, keys.index(k)))
            same("Any query of a dict of int keys", outcome(in_dict, box), want, (len(keys), q))
            k = next((k for k in nkeys if k == q), None)
            want = ("TypeError", "unhashable type: 'set'") if isinstance(q, set) else ("ok", None if k is None else (k, keys.index(k)))
            same("Any query of a dict of native int keys", outcome(in_dict, box, dn), want, (len(keys), q))


def any_box(x, desc):
    # a box of Python value x as Any's (desc: the descriptor A of a set's or a dict's Any items)
    if x is None:
        return C.new_box("none", 0)
    if isinstance(x, (bool, int, float)):
        return C.dyn_box(x)
    if isinstance(x, str):
        return C.new_box("str", HEAP.new_str(x.encode(), 0))
    if isinstance(x, (set, frozenset)):
        s = rt.pys_set_new(desc)
        for e in x:
            rt.pys_set_add(s, HEAP.of(any_box(e, desc)))
        return C.new_box("frozenset" if isinstance(x, frozenset) else "set", HEAP.of(s))
    if isinstance(x, dict):
        d = rt.pys_dict_new(desc, 0)
        for k, v in x.items():
            rt.pys_dict_set(d, HEAP.of(any_box(k, desc)), HEAP.of(any_box(v, desc)))
        return C.new_box("dict", HEAP.of(d))
    l = rt.pys_list_new(0)
    for e in x:
        rt.pys_list_append(l, HEAP.of(any_box(e, desc)))
    if isinstance(x, list):
        return C.new_box("list", HEAP.of(l))
    return C.new_box("tuple", HEAP.of(rt.pys_vtuple_from(HEAP.P(C.w(HEAP.of(l) + 16)), len(x))))


def any_norm(x):
    # a value with its type, a float's by its repr (nan, -0.0), a set's elements in order
    if isinstance(x, float):
        return ("float", repr(x))
    if isinstance(x, (list, tuple)):
        return (type(x).__name__, [any_norm(e) for e in x])
    if isinstance(x, (set, frozenset)):
        return (type(x).__name__, sorted((any_norm(e) for e in x), key=repr))
    return (type(x).__name__, x)


def any_value(p):
    # the Python value of an Any box (None, a number, a str, a list, a tuple, a set or a frozenset)
    a = HEAP.of(p)
    t, v = C.w(a), C.w(a + 8)
    k = C.w(t)
    if k <= 3:
        return None if k == 0 else C.dyn_value(p)
    if k == 4:
        return bytes(HEAP.read(v + 24, C.w(v))).decode("utf-8", "surrogateescape")
    if k == 5 or k == 7:
        items = C.w(v + 16) if k == 5 else v + 16
        xs = [any_value(HEAP.P(C.w(items + 8 * i))) for i in range(C.w(v))]
        return xs if k == 5 else tuple(xs)
    if k == 13 or k == 14:
        l = HEAP.of(rt.pys_set_list(HEAP.P(v)))
        xs = {any_value(HEAP.P(C.w(C.w(l + 16) + 8 * i))) for i in range(C.w(l))}
        return xs if k == 13 else frozenset(xs)
    raise rt_heap.Fault(f"a box of kind {k}")


def fuzz_dyn_iter():
    # runtime.py's iteration of Any values (pys_dyn_iter and pys_dyn_next as a for loop reads them,
    # pys_dyn_iter_box and pys_dyn_next_box as iter() and next(), pys_dyn_reversed and
    # pys_dyn_range_iter) against CPython's: the items of lists, tuples, strs, dicts, sets and
    # frozensets, forward and reversed; exhaustion that stays; ranges; a dict's or a set's change
    # during the iteration; list(), str.join()'s items, unpacking and list.extend() of each; and
    # the TypeErrors of what is no iterable, iterator or reversible
    lim = 1 << 63
    for _ in range(max(1, N // 20)):
        HEAP.reset()
        C.setup()
        desc = HEAP.new_str(b"A", 0)
        pool = [[], [1, "a", None], (), (2, 3, 5), "", "abc", "h\u00e9\u20ac\U0001d11e", {}, {1: "x", "k": 2, 3: 4},
                set(), {1, 2, 9}, frozenset({4, 7}), [R.randrange(-9, 9) for _ in range(R.randrange(12))]]
        x = R.choice(pool)
        bx = any_box(x, desc)
        nameof = {list: "list", tuple: "tuple", str: "str", dict: "dict", set: "set", frozenset: "frozenset"}

        def items(it, limit=64):
            out = []
            while len(out) < limit:
                v = rt.pys_dyn_next(it)
                if HEAP.of(v) == 0:
                    return out
                out.append(any_value(v))
            raise rt_heap.Fault("an iteration that does not end")

        def same_items(name, got, want):
            if isinstance(x, (set, frozenset)):  # (a set's order of strs is its hashes', which are not CPython's)
                got, want = (sorted(map(repr, got)), sorted(map(repr, want))) if got[0] == "ok" and want[0] == "ok" else (got, want)
            same(name, got, want, (x,))

        same_items("Any for loop", outcome(lambda: items(rt.pys_dyn_iter(bx))), ("ok", list(x)))
        it = rt.pys_dyn_iter(bx)
        items(it)
        same("Any exhausted iterator", HEAP.of(rt.pys_dyn_next(it)), 0, (x,))
        ib = rt.pys_dyn_iter_box(bx)
        if not (isinstance(x, str) and not x.isascii()):  # (KNOWN: runtime.c names every str's iterator str_ascii_iterator)
            same("Any iter() name", C.text(C.w(C.w(HEAP.of(ib)) + 16)), type(iter(x)).__name__, (x,))
        same("Any iter() of an iterator", HEAP.of(rt.pys_dyn_iter_box(ib)), HEAP.of(ib), (x,))
        got = []
        while True:
            v = rt.pys_dyn_next_box(ib)
            if HEAP.of(v) == 0:
                break
            got.append(any_value(v))
        same_items("Any next()", ("ok", got), ("ok", list(x)))
        same("Any next() of no iterator", outcome(rt.pys_dyn_next_box, bx), ("TypeError", f"'{nameof[type(x)]}' object is not an iterator"), (x,))
        want = outcome(lambda: list(reversed(x)))
        r = outcome(rt.pys_dyn_reversed, bx)
        if r[0] == "ok":
            same("Any reversed() name", C.text(C.w(C.w(HEAP.of(r[1])) + 16)), type(reversed(x)).__name__, (x,))
            r = outcome(lambda: items(rt.pys_dyn_iter(r[1])))
        same("Any reversed()", r, want, (x,))
        # a change during the iteration (CPython's outcome of the same steps): a dict's size, or its
        # keys at one size, forward and reversed; a set's size
        if isinstance(x, (dict, set)) and len(x) > 1:
            for how in ("grow", "swap", "swap reversed"):
                if isinstance(x, set) and how != "grow":
                    continue
                py = type(x)(x)
                pit = reversed(py) if how.endswith("reversed") else iter(py)
                next(pit)
                bx = any_box(x, desc)
                it = rt.pys_dyn_iter(rt.pys_dyn_reversed(bx) if how.endswith("reversed") else bx)
                rt.pys_dyn_next(it)
                if isinstance(x, set):
                    py.add(100)
                    rt.pys_set_add(HEAP.P(C.w(HEAP.of(bx) + 8)), HEAP.of(any_box(100, desc)))
                else:
                    d = HEAP.P(C.w(HEAP.of(bx) + 8))
                    if how != "grow":
                        gone = list(x)[-1] if how == "swap" else list(x)[0]
                        del py[gone]
                        rt.pys_dict_del(d, HEAP.of(any_box(gone, desc)))
                    py[100] = 0
                    rt.pys_dict_set(d, HEAP.of(any_box(100, desc)), HEAP.of(any_box(0, desc)))
                same("Any iteration of a changed " + nameof[type(x)] + " (" + how + ")", outcome(lambda: items(it)), outcome(lambda: list(pit)), (x,))
        # ranges, forward and reversed, past 64 bits' wrap
        start, stop = R.choice([0, 5, -7, -lim, lim - 3]), R.choice([0, 9, -20, lim - 1, -lim])
        step = R.choice([1, 2, -1, -3, 1 << 62, -(1 << 61)])
        for rev in (0, 1):
            r = range(start, stop, step)[:64]
            if not -lim <= r.stop < lim:
                continue
            ri = outcome(rt.pys_dyn_range_iter, r.start, r.stop, r.step, rev)
            got = outcome(lambda: items(rt.pys_dyn_iter(ri[1]), 100)) if ri[0] == "ok" else ri
            same("Any range iterator" + (" reversed" if rev else ""), got, ("ok", list(reversed(r)) if rev else list(r)), (r, rev))
        # list(x), str.join()'s strs, unpacking and a list's extend by x
        same_items("Any list()", outcome(lambda: any_value(C.new_box("list", HEAP.of(rt.pys_dyn_list(any_box(x, desc)))))), ("ok", list(x)))
        strs = isinstance(x, str) or all(isinstance(e, str) for e in x)
        got = outcome(rt.pys_dyn_strs, any_box(x, desc))
        if got[0] == "ok":
            l = HEAP.of(got[1])
            got = ("ok", [bytes(HEAP.read(C.w(C.w(l + 16) + 8 * i) + 24, C.w(C.w(C.w(l + 16) + 8 * i)))).decode() for i in range(C.w(l))])
        want = ("ok", list(x)) if strs else outcome(lambda: "".join(x))
        same_items("Any str.join() items", got, want)
        for n in (len(x) - 1, len(x), len(x) + 1):
            if n < 0:
                continue
            def unpack(n=n):
                t = HEAP.of(rt.pys_dyn_unpack(any_box(x, desc), n))
                return [any_value(HEAP.P(C.w(t + 16 + 8 * i))) for i in range(C.w(t))]
            def ref_unpack(n=n):
                it = iter(x)
                out = []
                for e in it:
                    if len(out) == n:
                        raise ValueError(f"too many values to unpack (expected {n})")
                    out.append(e)
                if len(out) < n:
                    raise ValueError(f"not enough values to unpack (expected {n}, got {len(out)})")
                return out
            same_items("Any unpacking of " + str(n), outcome(unpack), outcome(ref_unpack))
        base = [7, "z"]
        la = any_box(base, desc)
        same_items("Any list.extend()", outcome(lambda: (rt.pys_dyn_inplace(la, any_box(x, desc), 0), any_value(la))[1]), ("ok", base + list(x)))
        la = any_box(base, desc)
        same("Any list.extend() by itself", outcome(lambda: (rt.pys_dyn_inplace(la, la, 0), any_value(la))[1]), ("ok", base + base), (base,))
        # whole ranges whose count is 2**63 or more, an unsigned pattern: their first items
        for r in (range(-lim, 0), range(-lim, 1), range(0, -lim - 1, -1), range(-lim, lim - 1), range(lim - 1, -lim, -3)):
            for rev in (0, 1):
                ri = outcome(rt.pys_dyn_range_iter, r.start, r.stop, r.step, rev)
                it = rt.pys_dyn_iter(ri[1]) if ri[0] == "ok" else None
                got = outcome(lambda: [any_value(rt.pys_dyn_next(it)) for _ in range(3)]) if it else ri
                want = [x for _, x in zip(range(3), reversed(r) if rev else iter(r))]
                same("Any range iterator of 2**63 items or more" + (" reversed" if rev else ""), got, ("ok", want), (r, rev))
        # what is no iterable, or not reversible
        for v, kind in ((None, "NoneType"), (7, "int"), (1.5, "float")):
            same("Any iter() of no iterable", outcome(rt.pys_dyn_iter_box, any_box(v, desc)), ("TypeError", f"'{kind}' object is not iterable"), (v,))
            same("Any reversed() of no sequence", outcome(rt.pys_dyn_reversed, any_box(v, desc)), ("TypeError", f"'{kind}' object is not reversible"), (v,))
            same("Any str.join() of no iterable", outcome(rt.pys_dyn_strs, any_box(v, desc)), ("TypeError", "can only join an iterable"), (v,))
            same("Any unpacking of no iterable", outcome(rt.pys_dyn_unpack, any_box(v, desc), 2), ("TypeError", f"cannot unpack non-iterable {kind} object"), (v,))


def fuzz_dyn_bind():
    # runtime.py's binding of Any calls' arguments (pys_dyn_bind, pys_dyn_star_extend and
    # pys_dyn_kw_merge) against CPython's: a random signature of positional-only, positional and
    # keyword-only parameters of names of several lengths, required or with defaults, called with
    # random positional and keyword arguments (unknown names, empty, with a NUL or past ASCII among
    # them, a parameter given twice, keys that are not strs) as a function, a
    # method (its receiver's slot filled: own 1), a classmethod (cls not a slot: off 1) or a closure
    # (its environment's slot filled and not counted: own 1, off -1); *x and **x of what is no
    # iterable or mapping, and a keyword given by two mappings
    sentinel = object()
    for _ in range(max(1, N // 10)):
        HEAP.reset()
        C.setup()
        desc = HEAP.new_str(b"A", 0)
        np = R.randrange(6)
        npos = R.randrange(np + 1)
        posonly = R.randrange(npos + 1)
        nreq = R.randrange(npos + 1)
        req = [j < nreq if j < npos else R.random() < 0.5 for j in range(np)]
        params = R.sample(["a", "b", "c", "dd", "e", "f1", "g_"], np)
        mode = R.choice(["function", "method", "classmethod", "closure"])
        lead = {"function": [], "method": ["self"], "classmethod": ["cls"], "closure": []}[mode]
        # CPython's function: the parameters after its receiver or cls, if any
        cp = lead + params
        cpo = posonly + len(lead) if posonly else 0
        cnpos = npos + len(lead)
        creq = [True] * len(lead) + req
        parts = []
        for j, name in enumerate(cp):
            if j == cpo and cpo:
                parts.append("/")
            if j == cnpos:
                parts.append("*")
            parts.append(name if creq[j] else name + "=D")
        if cpo == len(cp) and cpo:
            parts.append("/")
        ns = {"D": sentinel, "__name__": "m"}
        exec(f"def f({', '.join(parts)}):\n    return [{', '.join(cp)}]\n", ns)
        pos = [100 + i for i in range(R.randrange(npos + 3))]
        kw = {}
        for _ in range(R.randrange(4)):
            r = R.random()
            k = R.choice(params) if params and r < 0.7 else R.choice(["zz", "unknown", "", "\x00", "x y", "é", "\x00zz"]) if r < 0.9 else 7
            kw[k] = 200 + len(kw)
        want = outcome(lambda: ns["f"](*([0] if lead else []), *pos, **kw))
        if want[0] == "TypeError" and ". Did you mean" in want[1]:  # (CPython's hint, which Pystachy does not give)
            want = (want[0], want[1][:want[1].index(". Did you mean")])
        if want[0] == "ok":
            want = ("ok", [None if v is sentinel else v for v in want[1][len(lead):]])
        else:
            want = (want[0], b(want[1]))  # (the message as a Pystachy str: a key may be past ASCII)
        # runtime.py's: its names and counts as the compiler gives them
        names = (["self"] if mode == "method" else ["env"] if mode == "closure" else []) + params
        own = 1 if mode in ("method", "closure") else 0
        off = {"function": 0, "method": 0, "classmethod": 1, "closure": -1}[mode]
        rflags = "1" * own + "".join("1" if q else "0" for q in req)
        pl = rt.pys_list_new(0)
        for v in pos:
            rt.pys_list_append(pl, HEAP.of(any_box(v, desc)))
        kd = rt.pys_dict_new(desc, 0)
        for k, v in kw.items():
            rt.pys_dict_set(kd, HEAP.of(any_box(k, desc)), HEAP.of(any_box(v, desc)))

        def bind():
            l = HEAP.of(rt.pys_dyn_bind(pl, kd, b("f"), b("\x01".join(names)), b(rflags), npos + own,
                                        posonly + own if posonly else 0, own, off))
            slots = [C.w(C.w(l + 16) + 8 * j) for j in range(C.w(l))]
            return [any_value(HEAP.P(a)) if a else None for a in slots[own:]]
        same("Any call's binding", outcome(bind), want, (mode, parts, pos, kw))
        # f(*x) and f(**a, **b): x's items, a's and b's entries, or the TypeError of what is no
        # iterable or mapping or of a keyword given twice. (A key that is no str is rejected later,
        # by the binding: the merge keeps it)
        exec("def g(*a, **k):\n    return list(a), k\n", ns)
        who = any_box("m.g()", desc)
        x = R.choice([None, 5, 1.5, "ab", [1, "z"], (3,), {4: 5}, {6}])
        dest = rt.pys_list_new(0)
        want = outcome(lambda: ns["g"](*x)[0])
        got = outcome(lambda: (rt.pys_dyn_star_extend(dest, any_box(x, desc), who, HEAP.P(1)),
                               [any_value(HEAP.P(C.w(C.w(HEAP.of(dest) + 16) + 8 * i))) for i in range(C.w(HEAP.of(dest)))])[1])
        same("Any f(*x)", got, want, (x,))
        dest = rt.pys_list_new(0)
        same("Any [*x]", outcome(lambda: (rt.pys_dyn_star_extend(dest, any_box(x, desc), who, HEAP.P(0)), C.w(HEAP.of(dest)))[1]),
             outcome(lambda: len([*x])), (x,))
        ma = R.choice([{}, {"p0": 1}, {"p0": 1, 3: 2}, {None: 0, "zz": 1}])
        mb = R.choice([{}, {"p1": 4}, {"p0": 5, "zz": 6}, {3: 7}, {None: 8}, 9, [("p0", 1)], "ab"])
        want = outcome(lambda: ns["g"](**ma, **mb)[1])
        if want == ("TypeError", "keywords must be strings"):
            want = ("ok", {**ma, **mb})
        dest = rt.pys_dict_new(desc, 0)

        def merge():
            for src in (ma, mb):
                rt.pys_dyn_kw_merge(dest, any_box(src, desc), who, HEAP.P(1), HEAP.P(2))
            d = HEAP.of(dest)
            out = {}
            for e in range(C.w(d + 16)):
                if rt.dict_live(dest, e):
                    out[any_value(HEAP.P(C.w(C.w(d + 32) + 8 * e)))] = any_value(HEAP.P(C.w(C.w(d + 40) + 8 * e)))
            return out
        same("Any f(**a, **b)", outcome(merge), want, (ma, mb))


def fuzz_dyn_arith():
    # runtime.py's arithmetic of Any values (pys_dyn_binop, pys_dyn_inplace, pys_dyn_unary,
    # pys_dyn_round and their promoting variants) against CPython's, over every pair of a pool of
    # None, bools, ints at and past 64 bits, floats, strs, lists, tuples, sets and frozensets (random
    # pairs, each with every operator, and each value with the unary operators and round()). A
    # module that does not promote ints raises OverflowError for an int result past 64 bits, which
    # CPython gives; the model computes what stays in runtime.c (a promoting int's operations, an
    # int's float, float ** float, // and % and round(x, n)) with CPython's own
    warnings.simplefilter("ignore", DeprecationWarning)  # (~True)
    any_desc = 0
    pool = [None, False, True, 0, 1, -1, 3, -7, 64, 255, (1 << 62) + 1, rt_heap.MIN, rt_heap.MAX, 1 << 64, -(1 << 70) - 3,
            0.0, -0.0, 1.5, -2.25, 1e308, float("inf"), float("nan"), "", "ab", " -42 ", "1_000", "2.5e3", "99999999999999999999",
            [], [1, "a"], (), (2, 3),
            {1, 2}, frozenset({2, 5})]

    def box(x):
        return any_box(x, any_desc)

    def norm(x):
        return any_norm(x)

    def unbox(p):
        return any_value(p)

    def got(f, *a):
        r = outcome(f, *a)
        return ("ok", norm(unbox(r[1]))) if r[0] == "ok" else r

    def wide(x):
        return type(x) is int and not rt_heap.MIN <= x <= rt_heap.MAX

    def fits(r):
        if isinstance(r, tuple):
            return all(fits(e) for e in r)
        return type(r) is not int or rt_heap.MIN <= r <= rt_heap.MAX

    def want(f, promote, *a):
        # CPython's outcome, or OverflowError for an int past 64 bits that a module which does not
        # promote ints makes of ints within them
        r = outcome(f, *a)
        if r[0] == "ok" and not promote and not any(wide(x) for x in a) and not fits(r[1]):
            return ("OverflowError", "integer result does not fit in 64 bits")
        if r[0] == "ok" and isinstance(r[1], complex):
            return ("ValueError", "math domain error")  # (a documented deviation: a negative float to a fractional power)
        return ("ok", norm(r[1])) if r[0] == "ok" else r

    def huge(op, x, y):
        num = type(x) in (int, bool) and type(y) in (int, bool)
        return num and (op == 6 and y > 64 and abs(x) > 1 or op == 7 and y > 64 and x != 0)

    def repeat(op, x, y):
        # (a sequence repeated past what memory holds: only the exception's class is CPython's)
        seq = isinstance(x, (str, list, tuple)) or isinstance(y, (str, list, tuple))
        return op == 2 and seq and any(type(n) in (int, bool) and abs(n) > 1000 for n in (x, y))

    names = ("+", "-", "*", "/", "//", "%", "**", "<<", ">>", "&", "|", "^", "divmod")
    iops = (operator.iadd, operator.isub, operator.imul, operator.itruediv, operator.ifloordiv, operator.imod, operator.ipow,
            operator.ilshift, operator.irshift, operator.iand, operator.ior, operator.ixor)
    for turn in range(max(1, N // 5)):
        HEAP.reset()
        C.setup()
        any_desc = HEAP.new_str(b"A", 0)
        x = pool[turn % len(pool)]
        for y in R.sample(pool, 4):
            for op in range(13):
                args = (x, names[op], y)
                if huge(op, x, y):
                    continue  # (an int ** or << that is past 64 bits all the same, which CPython would take too long to make)
                if op == 5 and isinstance(x, str):
                    continue  # (the program formats a str's %, as str.__mod__ does, before it asks for Any's arithmetic)
                for promote in (False, True):
                    w = want(C.DYN_OPS[op], promote, x, y)
                    f = rt.pys_dyn_binop_promote if promote else rt.pys_dyn_binop
                    g = got(f, box(x), box(y), op)
                    if repeat(op, x, y):
                        g, w = g[0], w[0]
                    same("Any " + names[op] + (" promoting" if promote else ""), g, w, args)
                    if op == 12:
                        continue
                    f = rt.pys_dyn_inplace_promote if promote else rt.pys_dyn_inplace
                    g = got(f, box(x), box(y), op)
                    w = want(lambda x, y: iops[op](copy.copy(x), y), promote, x, y)
                    if repeat(op, x, y):
                        g, w = g[0], w[0]
                    same("Any " + names[op] + "=" + (" promoting" if promote else ""), g, w, args)
        for op, fn in enumerate((operator.neg, operator.pos, operator.invert, abs)):
            for promote in (False, True):
                f = rt.pys_dyn_unary_promote if promote else rt.pys_dyn_unary
                same("Any unary " + ("-", "+", "~", "abs")[op] + (" promoting" if promote else ""), got(f, box(x), op),
                     want(fn, promote, x), (x,))
        # int(), float(), the number a float() argument takes, math.floor/ceil/trunc
        def wide_class(g, w):
            # (an int past 64 bits that a module which does not promote ints converts to: its
            # OverflowError's text is the conversion's, so only the class is CPython's)
            return (g[0], w[0]) if w[0] == "OverflowError" else (g, w)

        r = outcome(rt.pys_dyn_int_of, box(x))
        w = ("OverflowError", "") if wide(x) else want(int, False, x)
        same("Any int()", *wide_class(("ok", norm(r[1])) if r[0] == "ok" else r, w), (x,))
        same("Any int() promoting", got(rt.pys_dyn_int_box_of, box(x)), want(int, True, x), (x,))
        def fl(r):
            return ("ok", repr(r[1])) if r[0] == "ok" else r  # (a NaN by its repr)

        same("Any float()", fl(outcome(rt.pys_dyn_float_of, box(x))), fl(outcome(float, x)) if not isinstance(x, (list, tuple, set, frozenset)) else
             ("TypeError", "float() argument must be a string or a real number, not '" + type(x).__name__ + "'"), (x,))
        same("Any real number", fl(outcome(rt.pys_dyn_real_of, box(x))),
             fl(outcome(float, x)) if isinstance(x, (bool, int, float)) else ("TypeError", "must be real number, not " + type(x).__name__), (x,))
        for mode, fn in enumerate((math.floor, math.ceil, math.trunc)):
            for promote in (False, True):
                w = (want(fn, promote, x) if isinstance(x, (bool, int, float))
                     else ("TypeError", ("type " + type(x).__name__ + " doesn't define __trunc__ method") if mode == 2 else "must be real number, not " + type(x).__name__))
                same("Any " + fn.__name__ + (" promoting" if promote else ""), *wide_class(got(rt.pys_dyn_rounding, box(x), mode, int(promote)), w), (x,))
        for n in (None, 0, 2, -1, -2, -20, 1 << 64, -(1 << 64), True, "a", 1.5):
            for promote in (False, True):
                f = rt.pys_dyn_round_promote if promote else rt.pys_dyn_round
                g = got(f, box(x), HEAP.P(0) if n is None else box(n))
                if type(x) in (int, bool) and type(n) is int and n < rt_heap.MIN:
                    w = ("ok", norm(0))  # (CPython's, which it would make 10 ** 2 ** 64 for)
                else:
                    w = want(round, promote, x) if n is None else want(round, promote, x, n)
                if w[0] == "OverflowError" and not promote:
                    g, w = g[0], w[0]  # (the text of a float's or a rounding's that is past 64 bits is the conversion's)
                same("Any round" + (" promoting" if promote else ""), g, w, (x, n))


def fuzz_bigints():
    # runtime.py's promoting ints (pys_big_*) against CPython's ints: each operation of two words,
    # (lo, hi), at and past the edges of 64 bits, its result demoted where it fits; comparisons
    # with floats, conversions from and to floats, rounding, hashes, bit counts, format(), pow()
    # with a modulus and sum(). The Mpz arithmetic itself (mpz.c) is the model's, CPython's
    HEAP.reset()
    C.setup()
    lim = 1 << 63
    edges = [0, 1, -1, 2, 3, 7, -7, 10, (1 << 30) - 1, 1 << 30, 1 << 31, 1 << 62, lim - 1, -lim, -lim + 1, lim, -lim - 1,
             1 << 64, -(1 << 64), (1 << 90) + 3, -(1 << 100), 3 ** 50, 10 ** 30, -(10 ** 19)]

    def pick():
        r = R.randrange(4)
        if r == 0:
            return R.choice(edges)
        if r == 1:
            return R.randrange(-(1 << 70), 1 << 70)
        if r == 2:
            return R.randrange(-(1 << 200), 1 << 200)
        return R.choice(edges) + R.randrange(-3, 4)

    def two(v):
        return (v, HEAP.P(0)) if -lim <= v < lim else (0, HEAP.P(C.new_mpz(v)))

    def value(r):
        lo, hi = r
        h = HEAP.of(hi)
        if h and (lo != 0 or -lim <= C.mpz_value(h) < lim):
            raise rt_heap.Fault(f"a result not demoted: ({lo}, an Mpz of {C.mpz_value(h)})")
        return C.mpz_value(h) if h else lo

    def shown(r):
        # (an int past 1000 bits in hex, which has no limit of digits)
        return (r[0], hex(r[1])) if r[0] == "ok" and type(r[1]) is int and abs(r[1]) >> 1000 else r

    def got(f, *a):
        return shown(outcome(lambda: value(f(*a))))

    def ref(f, *a):
        return shown(outcome(f, *a))

    def args(*a):
        return tuple(hex(v) if type(v) is int and abs(v) >> 1000 else v for v in a)

    names = ("+", "-", "*", "//", "%", "&", "|", "^", "<<", ">>", "**")
    pyops = (operator.add, operator.sub, operator.mul, operator.floordiv, operator.mod, operator.and_, operator.or_,
             operator.xor, operator.lshift, operator.rshift, operator.pow)
    for _ in range(max(1, N)):
        HEAP.reset()
        C.setup()
        x, y = pick(), pick()
        for op in range(11):
            k = y
            if op == 8 and (R.randrange(3) or 10000 < y < 1 << 62):
                k = R.choice([0, 1, 30, 63, 64, 100, -1, 1 << 62, 1 << 64])
            if op == 10:
                k = R.choice([0, 1, 2, 3, 13, 64, 100, -1, -5, 1 << 64])
                if abs(k) >= 1 << 64:
                    x = R.choice([0, 1, -1, 2, x])
            if op == 9 and R.randrange(2):
                k = R.choice([0, 1, 29, 30, 63, 64, 1000, 1 << 64, -2])
            if op == 10 and k < 0:
                want = ("ValueError", "negative exponent for int ** int") if x != 0 else ("ZeroDivisionError", "0.0 cannot be raised to a negative power")
            elif op == 8 and k >= 1 << 62 and x != 0:
                want = ("MemoryError", "")
            elif op == 10 and k >= 1 << 64 and abs(x) > 1:
                want = ("MemoryError", "")
            else:
                want = ref(pyops[op], x, k)
            same("big " + names[op], got(rt.pys_big_op, *two(x), *two(k), op), want, args(x, k))
        same("big cmp", outcome(rt.pys_big_cmp, *two(x), *two(y)), ("ok", (x > y) - (x < y)), (x, y))
        same("big hash", outcome(rt.pys_big_hash, *two(x)), ("ok", hash(x)), (x,))
        same("big bit_length", outcome(rt.pys_big_bit_length, *two(x)), ("ok", x.bit_length()), (x,))
        same("big bit_count", outcome(rt.pys_big_bit_count, *two(x)), ("ok", x.bit_count()), (x,))
        same("big float", outcome(rt.pys_big_float, *two(x)), outcome(float, x), (x,))
        if y != 0:
            same("big /", outcome(rt.pys_big_truediv, *two(x), *two(y)), outcome(operator.truediv, x, y), (x, y))
        # a quotient halfway between two floats: an odd 54-bit significand, which rounds to the even one
        t = ((1 << 53) + 2 * R.randrange(1 << 52) + 1) << R.randrange(10, 900)
        u = R.choice([1, 2, 1 << 70, -(1 << 64)])
        same("big / of a tie", outcome(rt.pys_big_truediv, *two(t), *two(u)), outcome(operator.truediv, t, u), args(t, u))
        d = R.choice([0.0, -0.0, 1.5, -2.5, 2.0 ** 63, -(2.0 ** 63), 2.0 ** 64 + 4096.0, 1e19, -1e300, float(x), float("inf"), float("nan"),
                      float(x) * (1 + 2.0 ** -52)])
        cmpf = 2 if d != d else (x > d) - (x < d)
        same("big cmp float", outcome(rt.pys_big_cmp_float, *two(x), d), ("ok", cmpf), (x, d))
        same("big from float", got(rt.pys_big_from_float, d), outcome(int, d), (d,))
        same("big round", got(rt.pys_big_round, d), outcome(round, d), (d,))
        n = R.choice([0, 3, -1, -2, -5, -18, -19, -20, -40, -400, -(1 << 62)])
        want = ("ok", 0) if n < -x.bit_length() - 1 else ref(round, x, n)
        same("big round(x, n)", got(rt.pys_big_round_int, *two(x), n), want, (x, n))
        spec = R.choice(["", "d", "x", "X", "o", "b", "#x", "+,", "_b", ">60", "e", ".3g", "%", "c", "n"])
        if spec != "n":
            same("big format", wout(rt.pys_big_format, *two(x), b(spec)), outcome(format, x, spec), (x, spec))
        m = R.choice([y, 7, -7, 1, -1, 0, 1 << 64, (1 << 61) - 1])
        e = R.choice([y % 1000, 0, 1, 5, -1, -3, 1 << 64])
        if m != 0 and e < 0 and math.gcd(x, m) != 1:
            pw = ("ValueError", "base is not invertible for the given modulus")
        else:
            pw = ref(pow, x, e, m)
        same("big pow(x, e, m)", got(rt.pys_big_powmod, *two(x), *two(e), *two(m)), pw, (x, e, m))
    # sum() of a list of ints, some past 64 bits (a companion holds their Mpz)
    for _ in range(max(1, N // 10)):
        HEAP.reset()
        C.setup()
        C.opt = 1
        xs = [pick() if R.randrange(4) == 0 else R.choice([lim - 1, -lim, 5, -3, 1 << 62]) for _ in range(R.randrange(8))]
        l = rt.pys_list_new(0)
        for v in xs:
            if -lim <= v < lim:
                rt.pys_list_append(l, v)
            else:
                rt.pys_list_append_big(l, HEAP.P(C.new_mpz(v)))
        start = R.choice([0, lim - 1, 1 << 70])
        same("big sum", got(rt.pys_big_sum, l, *two(start)), ref(sum, xs, start), (xs, start))


def fuzz_dicts():
    # runtime.py's dicts against CPython's, an operation at a time: the result or the error, then
    # the table, whose entries are CPython's items in CPython's order. Int keys, str keys in
    # both hash schemes, objects with a __hash__ of their own (whose probes are runtime.c's, here
    # its twin) and ints past 64 bits as keys and values. An __eq__ that changes a dict during a
    # lookup has no CPython to compare with here: the storage must stay sound
    global fails, cases
    none = -(1 << 63)
    for round in range(max(1, N // 25)):
        for mode in ("int", "str", "str!", "obj", "big"):
            HEAP.reset()
            C.setup()
            C.opt = int(mode == "big")
            Key.hook = None
            kind = {"int": 0, "big": 0, "str": 1, "str!": 3}.get(mode) if mode != "obj" else HEAP.new_str(b"H000", 0)
            dicts = []
            if mode == "obj":
                pool = [Key(hv, v) for hv in (0, 0, 1, 8, 16, 17, -2, 1 << 40) for v in range(4)]
                for x in pool:
                    x.addr = C.new_obj(x)
            elif mode in ("str", "str!"):
                pool = ["", "a", "b", "ab", "ba", "abc"] + [chr(97 + i % 26) * (1 + i // 26) for i in range(60)]
            else:
                pool = [0, 1, 2, 3, -1, -2, 7, 8, 9, 15, 16, 24, 32, MAXI, none, none + 1] + list(range(40, 100))
                if mode == "big":
                    pool += [1 << 63, -(1 << 63) - 1, 1 << 64, (1 << 70) + 3, 4 - (1 << 64)]
            grow = R.randrange(4) == 0  # (some rounds fill their tables past the small ones)

            def a_key():
                return R.choice(pool) if grow or mode == "obj" else R.choice(pool[: 10 + R.randrange(10)])

            def a_value():
                if mode == "big" and R.randrange(4) == 0:
                    return R.choice([1 << 63, -(1 << 64), (1 << 80) + 1])
                return R.choice([0, 1, -1, 7, none, MAXI, R.randrange(1000)])

            def word(x):
                # key x as the runtime takes it: its word, and its Mpz where it is past 64 bits
                if mode in ("str", "str!"):
                    return HEAP.new_str(x.encode(), 0), _rt.nil()
                if mode == "obj":
                    return x.addr, _rt.nil()
                if none <= x <= MAXI:
                    return x, _rt.nil()
                return 0, HEAP.P(C.new_mpz(x))

            def vword(v):
                return (v, _rt.nil()) if none <= v <= MAXI else (0, HEAP.P(C.new_mpz(v)))

            def entry(d, x):
                # the entry of key x, or -1: what compiled code calls for a key that may be past 64 bits
                w, m = word(x)
                return rt.pys_dict_big_find(d.ptr, w, m) if mode == "big" else rt.pys_dict_find(d.ptr, w)

            def value(d, e):
                m = rt.pys_dict_big_val(d.ptr, e).addr
                return C.mpz_value(m) if m else rt.pys_dict_val(d.ptr, e)

            def key_at(d, e):
                m = rt.pys_dict_big_key(d.ptr, e).addr
                return C.mpz_value(m) if m else C.element(rt.pys_dict_key(d.ptr, e), kind)

            def store(d, x, v):
                w, m = word(x)
                vw, vm = vword(v)
                if mode != "big":
                    rt.pys_dict_set(d.ptr, w, vw)
                elif m.addr:
                    rt.pys_dict_entry_set_big(d.ptr, rt.pys_dict_big_put(d.ptr, w, m), vw, vm)
                else:
                    rt.pys_dict_set_big(d.ptr, w, vw, vm)

            def new(items, atomic):
                d = HeapDict((rt.pys_dict_new_atomic if atomic else rt.pys_dict_new)(kind, R.choice([0, 0, 3, 6, 9, 40])), {})
                for x, v in items:
                    store(d, x, v)
                    d.ref[x] = v
                dicts.append(d)
                return d

            def sound(d, after):
                global fails, cases
                have, fault = dict_table(d, mode)
                cases += 1
                if fault == "" and have != list(d.ref.items()):
                    fault = f"items {have[:8]}, CPython's {list(d.ref.items())[:8]}"
                if fault != "":
                    fails += 1
                    stop()
                    if fails <= 20:
                        print(f"FAIL dict after {after} ({mode}): {fault}")
                return fault == ""

            def heap_list(xs):
                l = rt.pys_list_new(len(xs)) if mode in ("str", "str!", "obj") else rt.pys_list_new_atomic(len(xs))
                for x in xs:
                    w, m = word(x)
                    if m.addr:
                        rt.pys_list_append_big(l, m)
                    else:
                        rt.pys_list_append(l, w)
                return l

            def values(l, k):
                # the items of heap list l as CPython values: keys of this kind, or (k == 0) ints
                a = HEAP.of(l)
                out = []
                for i, w in enumerate(HEAP.words(C.w(a + 16), C.w(a))):
                    m = rt.pys_rt_lbig(l, i).addr
                    out.append(C.mpz_value(m) if m else C.element(w, k))
                return out

            atomic = R.randrange(2) == 1
            for _ in range(3):
                new([(a_key(), a_value()) for _ in range(R.choice([0, 1, 3, 5, 9, 30]))], atomic)
            for _ in range(60):
                d = R.choice(dicts)
                o = R.choice(dicts)
                x = a_key()
                v = a_value()
                w, m = word(x)
                made = None
                hooked = False
                if mode == "obj" and R.randrange(3) == 0:
                    # the program's __eq__, at one of the next comparisons: it changes d or o
                    count = [R.randrange(1, 4)]
                    victim = R.choice([d, o])
                    change = R.choice(["set", "pop_default", "clear", "grow"])
                    extra = [a_key() for _ in range(12)]

                    def hook():
                        nonlocal hooked
                        count[0] -= 1
                        if count[0] == 0:
                            Key.hook = None
                            hooked = True
                            if change == "clear":
                                rt.pys_dict_clear(victim.ptr)
                            elif change == "grow":
                                for e in extra:
                                    rt.pys_dict_set(victim.ptr, e.addr, 5)
                            else:
                                getattr(rt, "pys_dict_" + change)(victim.ptr, extra[0].addr, 6)
                    Key.hook = hook
                op = R.choice(("set set set get getitem has pop pop_default del setdefault popitem clear copy from update fromkeys fromkeys_dict "
                               "keys values items iterate reversed eq_find eq_pair_find entry_del" + (" update_pairs getbox popbox entry" if mode != "big" else " narrow")).split())
                if op == "set":
                    got, want = outcome(store, d, x, v), outcome(d.ref.__setitem__, x, v)
                elif op == "get":
                    def get():
                        e = entry(d, x)
                        return -5 if e < 0 else value(d, e)
                    got, want = outcome(get) if mode == "big" else outcome(rt.pys_dict_get, d.ptr, w, -5), ("ok", d.ref.get(x, -5))
                elif op == "getitem":
                    if mode == "big":
                        got = outcome(lambda: value(d, rt.pys_dict_big_entry(d.ptr, w, m)))
                    else:
                        got = outcome(rt.pys_dict_getitem, d.ptr, w)
                    want = outcome(d.ref.__getitem__, x)
                elif op == "has":
                    got, want = outcome(lambda: int(entry(d, x) >= 0)) if mode == "big" else outcome(rt.pys_dict_has, d.ptr, w), ("ok", int(x in d.ref))
                elif op in ("pop", "pop_default"):
                    def big_pop():
                        # pys_dict_bkey_big_pop: by a promoting int key, a promoting int's two words (the default's)
                        lo, b = rt.pys_dict_bkey_big_pop(d.ptr, w, m, int(op == "pop_default"), -7, _rt.nil())
                        return C.mpz_value(b.addr) if b.addr else lo
                    if mode == "big":
                        got = outcome(big_pop)
                    elif op == "pop":
                        got = outcome(rt.pys_dict_pop, d.ptr, w)
                    else:
                        got = outcome(rt.pys_dict_pop_default, d.ptr, w, -7)
                    want = outcome(d.ref.pop, x) if op == "pop" else ("ok", d.ref.pop(x, -7))
                elif op == "del":
                    def delete():
                        del d.ref[x]
                    def take():
                        rt.pys_dict_del(d.ptr, w)
                    got = outcome(rt.pys_dict_big_del, d.ptr, w, m) if mode == "big" else outcome(take)
                    want = outcome(delete)
                elif op == "setdefault":
                    def big_setdefault():
                        # pys_dict_bkey_big_setdefault: the value there, or the default stored, as a promoting int
                        vw, vm = vword(v)
                        lo, b = rt.pys_dict_bkey_big_setdefault(d.ptr, w, m, vw, vm)
                        return C.mpz_value(b.addr) if b.addr else lo
                    got = outcome(big_setdefault) if mode == "big" else outcome(rt.pys_dict_setdefault, d.ptr, w, v)
                    want = outcome(d.ref.setdefault, x, v)
                elif op == "popitem":
                    def popitem():
                        t = (rt.pys_dict_big_popitem if mode == "big" else rt.pys_dict_popitem)(d.ptr)
                        k0, v0 = _rt.word(t, 0), _rt.word(t, 1)
                        big = mode == "big" and none in (k0, v0)
                        km = _rt.word(t, 2) if big else 0
                        vm = _rt.word(t, 3) if big else 0
                        return (C.mpz_value(km) if km else C.element(k0, kind), C.mpz_value(vm) if vm else v0)
                    got, want = outcome(popitem), outcome(d.ref.popitem)
                    if got[0] == want[0] == "KeyError":
                        got = want  # (the message is CPython's: 'popitem(): dictionary is empty')
                elif op == "clear":
                    got, want = outcome(rt.pys_dict_clear, d.ptr), outcome(d.ref.clear)
                elif op in ("copy", "from"):
                    # (an __eq__ that changes d while its keys are inserted: RuntimeError, as CPython's)
                    got, want = outcome(getattr(rt, "pys_dict_" + op), d.ptr), ("ok", None)
                    if got[0] == "ok":
                        made = HeapDict(got[1], dict(d.ref))
                        got = want
                elif op == "update":
                    got, want = outcome(rt.pys_dict_update, d.ptr, o.ptr), outcome(d.ref.update, o.ref)
                elif op == "update_pairs":
                    pairs = [(a_key(), a_value()) for _ in range(R.choice([0, 1, 4, 12]))]
                    l = rt.pys_list_new(len(pairs))
                    for pk, pv in pairs:
                        t = HEAP.new(16, "scan", "tuple")
                        C.put(t, word(pk)[0])
                        C.put(t + 8, pv)
                        rt.pys_list_append(l, t)
                    got, want = outcome(rt.pys_dict_update_pairs, d.ptr, l), outcome(d.ref.update, pairs)
                elif op == "fromkeys":
                    xs = [a_key() for _ in range(R.choice([0, 1, 4, 12, 40]))]
                    got, want = outcome(rt.pys_dict_fromkeys, kind, heap_list(xs), 3), ("ok", None)
                    if got[0] == "ok":
                        made = HeapDict(got[1], dict.fromkeys(xs, 3))
                        got = want
                elif op == "fromkeys_dict":
                    got, want = outcome(rt.pys_dict_fromkeys_dict, d.ptr, 4), ("ok", None)
                    if got[0] == "ok":
                        made = HeapDict(got[1], dict.fromkeys(d.ref, 4))
                        got = want
                elif op in ("keys", "values"):
                    got = outcome(lambda: values(getattr(rt, "pys_dict_" + op)(d.ptr), kind if op == "keys" else 0))
                    want = ("ok", list(d.ref) if op == "keys" else list(d.ref.values()))
                elif op == "items":
                    def items():
                        l = (rt.pys_dict_big_items if mode == "big" else rt.pys_dict_items)(d.ptr)
                        out = []
                        for t in HEAP.words(C.w(HEAP.of(l) + 16), C.w(HEAP.of(l))):
                            k0, v0 = C.w(t), C.w(t + 8)
                            big = mode == "big" and none in (k0, v0)
                            km = C.w(t + 16) if big else 0
                            vm = C.w(t + 24) if big else 0
                            out.append((C.mpz_value(km) if km else C.element(k0, kind), C.mpz_value(vm) if vm else v0))
                        return out
                    got, want = outcome(items), ("ok", list(d.ref.items()))
                elif op in ("iterate", "reversed"):
                    # a for loop's calls, and one that finds the dict another size
                    def loop():
                        out = []
                        used = C.w(HEAP.of(d.ptr))
                        step = 1 if op == "iterate" else -1
                        walk = rt.pys_dict_next if op == "iterate" else rt.pys_dict_prev
                        e = walk(d.ptr, 0 if op == "iterate" else rt.pys_dict_end(d.ptr) - 1, used, 0)
                        while e >= 0:
                            out.append((key_at(d, e), value(d, e)))
                            e = walk(d.ptr, e + step, used, len(out))
                        return out
                    got, want = outcome(loop), ("ok", list(d.ref.items()) if op == "iterate" else list(reversed(d.ref.items())))
                    same("dict-next-changed", outcome(rt.pys_dict_next, d.ptr, 0, len(d.ref) + 1, 0), ("RuntimeError", "dictionary changed size during iteration"), (mode,))
                elif op == "eq_find":
                    # each of o's entries looked up in d by the hash o keeps: d == o's steps
                    def eq_find():
                        out = []
                        e = rt.pys_dict_eq_next(o.ptr, 0)
                        while e >= 0:
                            f = rt.pys_dict_eq_find(d.ptr, o.ptr, e)
                            out.append(None if f < 0 else value(d, f))
                            e = rt.pys_dict_eq_next(o.ptr, e + 1)
                        return out
                    got, want = outcome(eq_find), ("ok", [d.ref.get(k0) for k0 in o.ref])
                elif op == "eq_pair_find":
                    # the same across two key layouts: the compiler's equality of the pair is code
                    # the lookup calls (_rt.call), given a key's word or, past 64 bits, its Mpz, and
                    # whether the hashes agree (where they do not, it tests the word alone). Where
                    # d is not o, some comparisons store keys into d first, which may give it a new
                    # table or change the key compared: the probe starts over
                    grow = [R.randrange(1, 4) if d is not o and R.randrange(3) != 0 else 0]

                    def equal(a, am, b, bm, samehash):
                        if grow[0] > 0:
                            grow[0] -= 1
                            if grow[0] == 0:
                                for y in [a_key() for _ in range(R.choice([1, 12]))]:
                                    yv = a_value()
                                    store(d, y, yv)
                                    d.ref[y] = yv
                        if am and a != 0 or bm and b != 0:
                            raise rt_heap.Fault(f"equal({a}, {am:#x}, {b}, {bm:#x}): a key past 64 bits comes as its Mpz, with a zero word")
                        if not samehash:
                            return int(a == b and am == bm)
                        va = C.mpz_value(am) if am else C.element(a, kind)
                        vb = C.mpz_value(bm) if bm else C.element(b, kind)
                        return int(va == vb)
                    code = HEAP.function(equal, "equal")

                    refs = []
                    queries = list(o.ref)

                    def ref_get(k0):
                        # (CPython's lookup in the reference runs __eq__ too, which is not the program's:
                        # the hook stays the runtime's)
                        hook, Key.hook = Key.hook, None
                        try:
                            return d.ref.get(k0)
                        finally:
                            Key.hook = hook

                    def eq_pair_find():
                        out = []
                        e = rt.pys_dict_eq_next(o.ptr, 0)
                        while e >= 0:
                            k0 = queries[len(out)] if len(out) < len(queries) else None
                            before, growing = ref_get(k0), grow[0] > 0
                            f = rt.pys_dict_eq_pair_find(d.ptr, o.ptr, e, code)
                            out.append(None if f < 0 else value(d, f))
                            # (the lookup whose comparisons stored keys: a key stored where its probe
                            # had already passed is not found, nor by CPython's lookdict, which starts
                            # over only where the table or the entry it compared changed)
                            after = ref_get(k0)
                            refs.append(out[-1] if growing and grow[0] == 0 and out[-1] in (before, after) else after)
                            e = rt.pys_dict_eq_next(o.ptr, e + 1)
                        return out
                    got, want = outcome(eq_pair_find), ("ok", refs)
                elif op == "entry_del":
                    def entry_del():
                        e = entry(d, x)
                        if e >= 0:
                            rt.pys_dict_entry_del(d.ptr, e)
                        return e >= 0
                    had = x in d.ref
                    d.ref.pop(x, None)
                    got, want = outcome(entry_del), ("ok", had)
                elif op == "narrow":
                    got = outcome(rt.pys_dict_narrow, d.ptr)
                    want = ("OverflowError", "Python int too large to convert to C long") if any(not none <= y <= MAXI for y in d.ref.values()) else ("ok", None)
                elif op in ("getbox", "popbox"):
                    def boxed():
                        b = getattr(rt, "pys_dict_" + op)(d.ptr, w, 0)
                        return -9 if b == 0 else C.boxes[b]
                    got, want = outcome(boxed), ("ok", d.ref.get(x, -9) if op == "getbox" else d.ref.pop(x, -9))
                else:
                    def set_entry():
                        e = rt.pys_dict_entry(d.ptr, w)
                        rt.pys_dict_entry_set(d.ptr, e, v)
                    def set_ref():
                        d.ref[x]
                        d.ref[x] = v
                    got, want = outcome(set_entry), outcome(set_ref)
                Key.hook = None
                if made is not None:
                    dicts.append(made)
                twice = []
                if hooked:
                    # no CPython outcome to compare with: no fault, and the tables stay sound
                    cases += 1
                    if got[0] not in ("ok", "KeyError", "RuntimeError"):
                        fails += 1
                        stop()
                        print(f"FAIL dict {op} ({mode}), with an __eq__ that changes a dict: {got}")
                    for s in dicts:
                        items = dict_table(s, mode)[0]
                        s.ref = dict(items)
                        if len(s.ref) != len(items):
                            # an __eq__ stored the key being stored in a hole that its lookup had
                            # passed: CPython's dict holds that key twice too (its lookup starts
                            # again only where the table or the entry it compared changed), which
                            # no dict of CPython's can stand for, so the rounds leave it
                            twice.append(s)
                    dicts[:] = [s for s in dicts if s not in twice]
                    if not dicts:
                        new([], atomic)
                    got = want
                same(f"dict-{op}", got, want, (mode, x if mode != "obj" else repr(x)))
                for s in (d, o, made):
                    if s is not None and s not in twice and not sound(s, op):
                        return


class Obj:
    # an object of a class of the program's: its __eq__, ordering and __repr__ are the program's
    # (pys_obj_*), here those of its value
    def __init__(self, v):
        self.v = v

    def __eq__(self, o):
        return self.v == o.v if isinstance(o, Obj) else NotImplemented

    def __lt__(self, o):
        return self.v < o.v

    def __le__(self, o):
        return self.v <= o.v

    def __gt__(self, o):
        return self.v > o.v

    def __ge__(self, o):
        return self.v >= o.v

    def __repr__(self):
        return f"Obj({self.v})"

    __hash__ = None


WALK_STRS = ["", "a", "ab", "it's", 'say "hi"', "both ' and \"", "tab\there", "nl\n\r", "\\", "\x00\x1f\x7f", "\xe9", "\u20acuro",
             "\U0001d11e", "\u200b", "\U000e0001", "\u0378", "\xa0", "\u2028", "ab\u0300c", "\ud7ff\ue000"]
WALK_FLOATS = [0.0, -0.0, 1.5, -2.5, 1e300, 1e-310, 1 / 3, 3.0, 2.0 ** 63, float("inf"), float("-inf"), 1e16, 12345.678]
BIG_J = [0, 5, -1, -(1 << 63), (1 << 63) - 1, 1 << 64, -(1 << 70), 10 ** 30, -(10 ** 25)]
KIND = {"i": int, "b": bool, "f": float, "s": str, "y": bytes, "L": list, "D": dict, "S": set, "F": frozenset, "T": tuple, "V": tuple}


def wtype(depth, numeric=False):
    # a random type, as a tuple of its letter and parts (numeric: only what CPython orders by
    # value with an int and a float in a union: ints, floats, and sequences of them)
    if numeric:
        r = R.randrange(7 if depth > 0 else 3)
        if r < 3:
            return (("i",), ("f",), ("b",))[r]
        if r == 3:
            return ("L", wtype(depth - 1, True))
        if r == 4:
            return ("T", [wtype(depth - 1, True) if R.randrange(4) else ("J",) for _ in range(R.randrange(4))])
        if r == 5:
            return ("U", [(3, ("i",)), (8, ("f",))]) if R.randrange(2) else ("V", wtype(depth - 1, True))
        inner = wtype(depth - 1, True)
        return inner if inner[0] == "?" else ("?", inner)
    r = R.randrange(14 if depth > 0 else 6)
    if r < 6:
        return (("i",), ("b",), ("f",), ("s",), ("O",), ("y",))[r]
    if r == 6:
        return ("L", wtype(depth - 1))
    if r == 7:
        return ("D", R.choice([("i",), ("s",)]), wtype(depth - 1))
    if r == 8:
        return (R.choice("SF"), ("i",))
    if r == 9:
        return ("T", [wtype(depth - 1) if R.randrange(4) else ("J",) for _ in range(R.randrange(4))])
    if r == 10:
        return ("V", wtype(depth - 1))
    if r == 11:
        inner = wtype(depth - 1)
        return inner if inner[0] == "?" else ("?", inner)
    if r == 12:
        # a union: members of distinct Python types (no bool beside int), each of a program-wide tag
        # (and no object compared by its __eq__: the compiler gives a union's classes P, by identity)
        inner = wtype(depth - 1)
        pool = [("i",), ("f",), ("s",), ("L", inner if not has(inner, "OSF") else ("s",)), ("T", [("i",), ("s",)]), ("D", ("s",), ("i",))]
        ms = R.sample(pool, R.randrange(2, 4))
        tags = R.sample(range(1, 30), len(ms))
        return ("U", list(zip(tags, ms)))
    return ("L", ("i",))


def wdesc(t):
    k = t[0]
    if k == "O":
        return "O000"
    if k in "LVSF?":
        return k + wdesc(t[1])
    if k == "D":
        return "D" + wdesc(t[1]) + wdesc(t[2])
    if k == "T":
        return "T" + str(len(t[1])) + "".join(wdesc(x) for x in t[1])
    if k == "U":
        # (a member that ends in an object's id ends at a '.')
        return "U" + str(len(t[1])) + ":" + "".join(f"{tag}:{wdesc(m)}" + ("." if re.search(r"[OPH][0-9]{3,}$", wdesc(m)) else "") for tag, m in t[1])
    return k


def wvalue(t, depth=0):
    # a CPython value of type t
    k = t[0]
    if k == "i":
        return R.choice([0, 1, -1, 7, 255, MAXI, -MAXI - 1, R.randrange(-1000, 1000)])
    if k == "b":
        return R.choice([False, True])
    if k == "f":
        return R.choice(WALK_FLOATS)
    if k == "s":
        return R.choice(WALK_STRS) if R.randrange(3) else text()
    if k == "y":
        return bytes(R.randrange(256) for _ in range(R.randrange(6)))
    if k == "J":
        return R.choice(BIG_J)
    if k == "O":
        return Obj(R.randrange(4))
    if k == "L":
        return [wvalue(t[1], depth + 1) for _ in range(R.randrange(4))]
    if k == "D":
        return {wvalue(t[1]): wvalue(t[2], depth + 1) for _ in range(R.randrange(4))}
    if k in "SF":
        xs = [R.randrange(-5, 40) for _ in range(R.randrange(12))]
        return ("set" if k == "S" else "frozenset", xs)  # (the insertion order: the table's order is CPython's)
    if k == "T":
        return tuple(wvalue(x, depth + 1) for x in t[1])
    if k == "V":
        return tuple(wvalue(t[1], depth + 1) for _ in range(R.randrange(4)))
    if k == "?":
        return None if R.randrange(3) == 0 else wvalue(t[1], depth)
    return wvalue(R.choice(t[1])[1], depth)


def wpy(v):
    # the CPython value of a generated one: a set made in its insertion order
    if isinstance(v, tuple) and len(v) == 2 and type(v[0]) is str and v[0] in ("set", "frozenset") and isinstance(v[1], list):
        return set(v[1]) if v[0] == "set" else frozenset(v[1])
    if isinstance(v, list):
        return [wpy(x) for x in v]
    if isinstance(v, tuple):
        return tuple(wpy(x) for x in v)
    if isinstance(v, dict):
        return {k: wpy(x) for k, x in v.items()}
    return v


def fbits(x):
    return struct.unpack("<q", struct.pack("<d", x))[0]


def wlay(t, v):
    # the word of value v of type t in runtime.c's layouts, on the heap
    k = t[0]
    if k in "ib":
        return int(v)
    if k == "f":
        return fbits(v)
    if k == "s":
        return HEAP.new_str(v.encode("utf-8"), 0)
    if k == "y":
        return HEAP.new_str(v, 0)
    if k == "O":
        return C.new_obj(v)
    if k == "L":
        atomic = t[1][0] in "ibf"
        l = (rt.pys_list_new_atomic if atomic else rt.pys_list_new)(len(v))
        for x in v:
            rt.pys_list_append(l, wlay(t[1], x))
        return HEAP.of(l)
    if k == "D":
        d = (rt.pys_dict_new_atomic if t[2][0] in "ibf" else rt.pys_dict_new)(0 if t[1][0] == "i" else 1, 0)
        for key, x in v.items():
            rt.pys_dict_set(d, wlay(t[1], key), wlay(t[2], x))
        return HEAP.of(d)
    if k in "SF":
        s = rt.pys_set_new(0)
        for x in v[1]:
            rt.pys_set_add(s, x)
        return HEAP.of(s)
    if k == "T":
        n = len(t[1])
        big = any(x[0] == "J" for x in t[1])
        a = HEAP.new(8 * (2 * n if big else n), "scan", "tuple")
        for i, (x, item) in enumerate(zip(t[1], v)):
            if x[0] == "J":
                fit = -(1 << 63) < item < (1 << 63)
                C.put(a + 8 * i, item if fit else -(1 << 63))
                C.put(a + 8 * (n + i), 0 if fit or item == -(1 << 63) else C.new_mpz(item))
            else:
                C.put(a + 8 * i, wlay(x, item))
            if big and x[0] != "J":
                C.put(a + 8 * (n + i), 0)
        return a
    if k == "V":
        a = HEAP.new(16 + 8 * len(v), "scan", "vtuple")
        C.put(a, len(v))
        C.put(a + 8, 0)
        for i, item in enumerate(v):
            C.put(a + 16 + 8 * i, wlay(t[1], item))
        return a
    if k == "?":
        if v is None:
            return 0
        if t[1][0] in "ibf":
            a = HEAP.new(16, "atomic", "box")
            C.put(a, wlay(t[1], v))
            C.put(a + 8, 0)
            return a
        return wlay(t[1], v)
    if v is None:
        return 0
    for tag, m in t[1]:
        if type(wpy(v)) is KIND[m[0]] or (m[0] == "f" and type(v) is float):
            a = HEAP.new(16, "scan", "union")
            C.put(a, tag)
            C.put(a + 8, wlay(m, v))
            return a
    raise AssertionError(f"no member of {wdesc(t)} holds {v!r}")


def walt(t):
    # another type whose values include t's, for == of two descriptors (eq.pair)
    k = t[0]
    r = R.randrange(3)
    if k == "i":
        return (("i",), ("?", ("i",)), ("U", [(4, ("i",)), (9, ("s",))]))[r]
    if k == "b":
        return (("b",), ("?", ("b",)), ("U", [(4, ("b",)), (9, ("s",))]))[r]
    if k == "f":
        return (("f",), ("?", ("f",)), ("U", [(5, ("i",)), (6, ("f",))]))[r]
    if k == "s":
        return (("s",), ("?", ("s",)), ("U", [(7, ("s",)), (2, ("f",))]))[r]
    if k == "L":
        return ("L", walt(t[1]))
    if k == "D":
        return ("D", t[1], walt(t[2]))
    if k == "T":
        same_items = len(t[1]) > 0 and all(x == t[1][0] and x[0] != "J" for x in t[1])
        return ("V", walt(t[1][0])) if same_items and r == 0 else ("T", [walt(x) if x[0] != "J" else x for x in t[1]])
    if k == "V":
        return ("V", walt(t[1]))
    if k == "?":
        inner = walt(t[1])
        return inner if inner[0] == "?" else ("?", inner)
    return t


def has(t, letters):
    if t[0] in letters:
        return True
    parts = t[1:] if t[0] != "U" and t[0] != "T" else [m for _, m in t[1]] if t[0] == "U" else t[1]
    return any(isinstance(x, tuple) and has(x, letters) for x in parts)


def only(t, letters):
    if t[0] not in letters:
        return False
    parts = t[1:] if t[0] != "U" and t[0] != "T" else [m for _, m in t[1]] if t[0] == "U" else t[1]
    return all(only(x, letters) for x in parts if isinstance(x, tuple))


def erepr(f, *a):
    # repr() of the exception f(*a) raises (None if none), with the text of the args runtime.py
    # gave runtime.c's pys_rt_raise_args (the CPython model's)
    try:
        f(*a)
    except Exception as e:
        return f"{type(e).__name__}({e.pys_args})" if hasattr(e, "pys_args") else repr(e)
    return None


def wout(f, *a):
    # outcome's, with a str in the heap as its text
    r = outcome(f, *a)
    return (r[0], r[1].text()) if r[0] == "ok" and isinstance(r[1], rt_heap.Str) else r


def fuzz_walks():
    # repr(), == and < <= > >= of values that a descriptor describes (runtime.py's walks), against
    # CPython's: values of a random type laid out in runtime.c's layouts, and == of two
    # descriptors of the same values (eq.pair). Ints past 64 bits are promoting ints, items of a
    # tuple; objects are a class's of the program, whose __eq__, ordering and __repr__ it defines
    for _ in range(N):
        HEAP.reset()
        C.setup()
        C.opt = 1
        t = wtype(R.randrange(4))
        d = wdesc(t)
        ds = HEAP.as_str(HEAP.new_str(d.encode(), 0))
        v = wvalue(t)
        w = wlay(t, v)
        p = wpy(v)
        same("walk-repr", wout(rt.pys_repr, w, ds), ref(lambda: repr(p)), (d, p))
        same("walk-repr-marks", sorted(C.busy), [], (d, p))  # (each repr under way is ended)
        # ==, and the orderings where every float is a number (a NaN's identity, which CPython keeps
        # in a container, an unboxed float has not)
        v2 = wvalue(t) if R.randrange(2) else v
        w2 = w if v2 is v and R.randrange(2) else wlay(t, v2)
        p2 = p if w2 == w else wpy(v2)
        if not has(t, "y"):
            same("walk-eq", outcome(rt.pys_eq, w, w2, ds), ref(lambda: int(p == p2)), (d, p, p2))
        tn = wtype(R.randrange(3), True)
        dn = HEAP.as_str(HEAP.new_str(wdesc(tn).encode(), 0))
        a, b2 = wvalue(tn), wvalue(tn)
        pa, pb = wpy(a), wpy(b2)
        wa, wb = wlay(tn, a), wlay(tn, b2)
        op = R.randrange(4)
        cmp = (lambda x, y: x < y, lambda x, y: x <= y, lambda x, y: x > y, lambda x, y: x >= y)[op]
        same("walk-order", outcome(rt.pys_cmpop, wa, wb, dn, op), ref(lambda: int(cmp(pa, pb))), (wdesc(tn), pa, pb, op))
        if not has(t, "OySF"):
            # == of two descriptors: the same type's values, laid out as another type that holds them
            t2 = walt(t)
            d2 = HEAP.as_str(HEAP.new_str(wdesc(t2).encode(), 0))
            w3 = wlay(t2, v2)
            same("walk-eq-pair", outcome(rt.pys_eq_pair, w, w3, ds, d2), ref(lambda: int(p == p2)), (d, wdesc(t2), p, p2))
        if has(t, "O") and only(t, "OLTV"):
            # the orderings of objects: theirs, the program's
            same("walk-order-obj", outcome(rt.pys_cmpop, w, w2, ds, op), ref(lambda: int(cmp(p, p2))), (d, p, p2, op))
    # deterministic: a recursive alias's 512 edges (list[R], descriptor LR1:), then the 513th, which
    # RecursionError ends (CPython's own limit is the interpreter's); an int past CPython's 4300
    # digits; a list being printed again through its own item
    was = sys.getrecursionlimit()
    sys.setrecursionlimit(max(was, 20000))  # (runtime.py's walks recurse here as compiled)
    for depth, want in [(512, None), (513, "RecursionError")]:
        HEAP.reset()
        C.setup()
        ds = HEAP.as_str(HEAP.new_str(b"LR1:", 0))
        chains = []
        for _ in range(2):
            inner = rt.pys_list_new(0)
            for _ in range(depth):
                outer = rt.pys_list_new(1)
                rt.pys_list_append(outer, HEAP.of(inner))
                inner = outer
            chains.append(HEAP.of(inner))
        p = []
        for _ in range(depth):
            p = [p]
        got = wout(rt.pys_repr, chains[0], ds)
        same("walk-deep-repr", got[0], want or "ok", (depth,))
        if want is None:
            same("walk-deep-repr-text", got[1], b(repr(p)), (depth,))
        same("walk-deep-eq", outcome(rt.pys_eq_pair, chains[0], chains[1], ds, ds)[0], want or "ok", (depth,))
    sys.setrecursionlimit(was)
    HEAP.reset()
    C.setup()
    C.opt = 1
    t = ("T", [("J",), ("i",)])
    ds = HEAP.as_str(HEAP.new_str(b"T2Ji", 0))
    for v in [(10 ** 4299, 1), (10 ** 4300, 2)]:
        same("walk-digits", wout(rt.pys_repr, wlay(t, v), ds), ref(lambda: repr(v)), (len(str(v[0])) if v[0] < 10 ** 4300 else 4301,))
    l = rt.pys_list_new(1)
    ds = HEAP.as_str(HEAP.new_str(b"LO000", 0))
    rt.pys_list_append(l, C.new_obj(Obj(1)))
    same("walk-busy", wout(rt.pys_repr, HEAP.of(l), ds), ("ok", "[Obj(1)]"), ())
    C.busy.add(HEAP.of(l))
    same("walk-busy", wout(rt.pys_repr, HEAP.of(l), ds), ("ok", "[...]"), ())


KEY_TYPES = ["T2ii", "T2is", "T3ibs", "T2iT2ii", "Vi", "T2Ji", "T2iO000", "T2i?i", "T2sT1s", "VT2ii"]


def ktype(d):
    # the type of descriptor d, as wtype makes them (O: an object of a class with __hash__, H)
    def part(i):
        c = d[i]
        if c in "ibsfJ":
            return (c,), i + 1
        if c == "O":
            return ("O",), i + 4
        if c == "?":
            t, j = part(i + 1)
            return ("?", t), j
        if c == "V":
            t, j = part(i + 1)
            return ("V", t), j
        n = int(d[i + 1])
        items, j = [], i + 2
        for _ in range(n):
            t, j = part(j)
            items.append(t)
        return ("T", items), j
    return part(0)[0]


def kdesc(t):
    # wdesc's, but an object of a class with __hash__ is H<id>
    return wdesc(t).replace("O000", "H000")


def kvalue(t):
    # a small value of type t, so that keys collide and repeat
    k = t[0]
    if k == "i":
        return R.choice([0, 1, 2, 3, -1, 7, MAXI])
    if k == "b":
        return R.choice([False, True])
    if k == "s":
        return R.choice(["", "a", "b", "ab"])
    if k == "J":
        return R.choice([0, 1, -1, 1 << 64, -(1 << 70)])
    if k == "O":
        v = R.randrange(4)
        return Key(v // 2, v)  # (equal objects hash alike; unequal ones may collide)
    if k == "?":
        return None if R.randrange(3) == 0 else kvalue(t[1])
    if k == "V":
        return tuple(kvalue(t[1]) for _ in range(R.randrange(3)))
    return tuple(kvalue(x) for x in t[1])


def fuzz_keys():
    # hash() by descriptor against CPython's, of ints, bools, floats, None, objects with a __hash__,
    # promoting ints, frozensets and tuples of them (a str's hash is not CPython's); and sets and
    # dicts whose elements and keys are tuples: a set of tuples whose hashes are CPython's iterates
    # in CPython's order, membership and the dict's items are CPython's
    for _ in range(N):
        HEAP.reset()
        C.setup()
        C.opt = 1
        t = wtype(R.randrange(3), True) if R.randrange(2) else (R.choice([("i",), ("b",), ("f",), ("J",)]) if R.randrange(3) else ("F", ("i",)))
        if t[0] == "J":
            t = ("T", [("J",), ("i",)])
        if t[0] in "LU" or has(t, "LU"):
            t = ("T", [("i",), ("f",)])
        v = wvalue(t)
        p = wpy(v)
        same("key-hash", outcome(rt.pys_hash, wlay(t, v), HEAP.as_str(HEAP.new_str(wdesc(t).encode(), 0))), outcome(lambda: hash(p)), (wdesc(t), p))
    for _ in range(N):
        HEAP.reset()
        C.setup()
        C.opt = 1
        d = R.choice(KEY_TYPES)
        t = ktype(d)
        kd = kdesc(t)
        kind = HEAP.new_str(kd.encode(), 0)
        cpython_hash = "s" not in kd  # (a str's hash is not CPython's: those sets' order is not)
        keys = [kvalue(t) for _ in range(R.randrange(1, 24))]
        words = {}

        def lay(v):
            w = wlay(t, v)
            words[w] = v
            return w

        # a set: its order, if its hashes are CPython's, and membership
        s = rt.pys_set_new(kind)
        ref = set()
        for v in keys:
            got = outcome(rt.pys_set_add, s, lay(v))
            ref.add(v)
            if got[0] != "ok":
                same("key-set-add", got, ("ok", None), (kd, v))
        have = [words[w] for w in HEAP.words(C.w(HEAP.of(rt.pys_set_list(s)) + 16), len(ref))]
        same("key-set-items", have if cpython_hash else sorted(map(repr, have)), list(ref) if cpython_hash else sorted(map(repr, ref)), (kd, keys))
        for _ in range(4):
            q = kvalue(t)
            same("key-set-has", outcome(rt.pys_set_has, s, lay(q)), ("ok", int(q in ref)), (kd, q, keys))
        # a dict: get, del and its items in insertion order
        dt = rt.pys_dict_new(kind, 0)
        dref = {}
        for i, v in enumerate(keys):
            if R.randrange(4) == 0 and dref:
                q = R.choice(list(dref)) if R.randrange(2) else kvalue(t)
                got = outcome(rt.pys_dict_del, dt, lay(q))
                want = ("ok", None) if q in dref else ("KeyError", "")
                if q in dref:
                    del dref[q]
                same("key-dict-del", got[0], want[0], (kd, q, keys))
            else:
                rt.pys_dict_set(dt, lay(v), i)
                dref[v] = i
        for _ in range(4):
            q = kvalue(t)
            same("key-dict-get", outcome(rt.pys_dict_get, dt, lay(q), -1), ("ok", dref.get(q, -1)), (kd, q, keys))
        a = HEAP.of(dt)
        n = C.w(a + 16)
        items = []
        for e in range(n):
            if rt.dict_live(dt, e):
                items.append((words[C.w(C.w(a + 32) + 8 * e)], C.w(C.w(a + 40) + 8 * e)))
        same("key-dict-items", items, list(dref.items()), (kd, keys))


def u8count(data):
    # the code points of a str's bytes as runtime.c's u8char reads them: a sequence that chr()
    # writes, else a byte
    n = i = 0
    while i < len(data):
        c = data[i]
        k = 1 if c > 0xF4 else 4 if c >= 0xF0 else 3 if c >= 0xE0 else 2 if c >= 0xC2 else 1
        if k > 1 and k <= len(data) - i and all(x & 0xC0 == 0x80 for x in data[i + 1 : i + k]):
            v = c & (0x7F >> k)
            for x in data[i + 1 : i + k]:
                v = v << 6 | (x & 0x3F)
            if not (v < (0x80 if k == 2 else 0x800 if k == 3 else 0x10000) or v > 0x10FFFF):
                i += k
                n += 1
                continue
        i += 1
        n += 1
    return n


def fuzz_str_memory():
    # str + str, the joined parts of an f-string and str * n in the heap: the bytes, the NUL
    # after them, the length, and a cached count of code points that is the str's or unset
    pieces = [b"", b"a", b"ab", b"\xc3\xa9", b"\xe2\x82\xac", b"\xe2\x82", b"\xac", b"\x82\xac", b"\xf0\x9d\x84\x9e", b"\xff", b"x" * 40]

    def heap_str():
        data = b"".join(R.choice(pieces) for _ in range(R.randrange(4)))
        return HEAP.as_str(HEAP.new_str(data, R.choice([0, u8count(data) + 1]))), data

    def result(f, *a):
        r = outcome(f, *a)
        if r[0] != "ok":
            return r
        addr = HEAP.of(r[1])
        n = C.w(addr)
        data = HEAP.read(addr + 24, n + 1)
        if data[n] != 0:
            return ("storage", "no NUL after the bytes")
        if C.w(addr + 8) != 0:
            return ("storage", "a dict hash in a new str")
        if C.w(addr + 16) not in (0, u8count(data[:n]) + 1):
            return ("storage", f"cached count {C.w(addr + 16) - 1} of a str of {u8count(data[:n])} code points")
        return ("ok", data[:n])

    for _ in range(N):
        HEAP.reset()
        C.setup()
        parts = [heap_str() for _ in range(8)]
        a, b = parts[0], parts[1]
        same("str-add", result(rt.pys_str_add, a[0], b[0]), ("ok", a[1] + b[1]), (a[1], b[1]))
        n = R.randrange(9)
        same("str-cat", result(rt.pys_str_cat, n, *[x[0] for x in parts]), ("ok", b"".join(x[1] for x in parts[:n])), (n, [x[1] for x in parts]))
        k = R.choice([-1, 0, 1, 2, 3, 7, MAXI])
        want = outcome(lambda: (a[1].decode("latin-1") * k).encode("latin-1"))
        same("str-mul", result(rt.pys_str_mul, a[0], k), want, (a[1], k))


def fuzz_fixed_strs():
    # runtime.py's fixed objects, in its own storage (statics), which the collector skips: the one
    # str of each byte (pys_rt_byte1: chr(), s[i], a 1-byte slice) and the one empty str
    # (pys_rt_str0), each the same object at each use and no other's, and the UTF-8 decoder's
    # table of the bytes' rows (pys_rt_utf8_rows)
    global fails, cases

    def fault(addr, data):
        n = C.w(addr)
        if n != len(data) or HEAP.read(addr + 24, n + 1) != data + b"\0":
            return f"{HEAP.read(addr + 24, n + 1)!r} of length {n}, not {data!r}"
        if C.w(addr + 16) not in (0, u8count(data) + 1):
            return f"cached count {C.w(addr + 16) - 1} of a str of {u8count(data)} code points"
        return ""

    for _ in range(max(1, N // 20)):
        HEAP.reset()
        C.setup()
        made = {}
        for _ in range(R.randrange(1, 40)):
            c = R.choice([0, 255, R.randrange(256), R.randrange(128)])
            key = c if R.randrange(4) else ""
            addr = HEAP.of(rt.pys_rt_byte1(c) if key != "" else rt.pys_rt_str0())
            bad = "another str of the same" if made.setdefault(key, addr) != addr else ""
            bad = bad or ("one str for two" if len(set(made.values())) != len(made) else "")
            bad = bad or next((f"{k!r}: {e}" for k, a in made.items() for e in [fault(a, b"" if k == "" else bytes([k]))] if e), "")
            same("fixed-str", ("ok", bad), ("ok", ""), (key, sorted(made, key=str)))
            if bad:
                break
        rows = [rt.pys_rt_utf8_rows() for _ in range(2)]
        got = HEAP.words(HEAP.of(rows[0]), 256) if HEAP.of(rows[0]) == HEAP.of(rows[1]) else "two tables"
        same("utf8-rows", ("ok", got), ("ok", [rt.pys_rt_utf8_row(b) for b in range(256)]), ())


class Boom(Exception):
    pass


class SortKey:
    """An object of the sorts' tests: ordered by its value alone, so that equal ones show the
    sort's stability, and each of its comparisons a step of the test's schedule (sort_schedule)."""
    def __init__(self, v):
        self.v = v

    def __lt__(self, other):
        SORT_STEPS.tick()
        return self.v < other.v

    def __repr__(self):
        return f"k{self.v}@{id(self) % 9973}"


class SortSchedule:
    """What the comparisons and key calls of one sort do, by their count: raise (Boom), add an item
    to the list being sorted, or sort another list in a try that catches what that raises. One
    schedule runs on CPython's list.sort, then on runtime.py's, which make the same comparisons."""
    def __init__(self):
        self.raise_at = self.grow_at = self.nest_at = -1
        self.count = 0
        self.grow = self.nest = None

    def tick(self):
        self.count += 1
        c = self.count
        if c == self.grow_at:
            self.grow()
        if c == self.nest_at:
            self.nest()
        if c == self.raise_at:
            raise Boom(c)


SORT_STEPS = SortSchedule()


def fuzz_sorts():
    # list.sort of objects whose __lt__ (or key=) may raise, add an item to the list sorted, or sort
    # another list in a try: the list afterwards, or once a try has run the unwind actions that a
    # raise leaves (pys_rt_sort_undo, pys_rt_untake), against CPython's. A program without try or
    # with registers no action, and its raise ends it: only the outcome counts there. Every
    # action is popped by the end of the sort that pushed it, and the sort running (keep_u) is
    # the one before it again
    global SORT_STEPS
    desc = "O001"

    def heap_list(xs):
        l = rt.pys_list_new(len(xs))
        for x in xs:
            rt.pys_list_append(l, C.new_obj(x))
        return l

    def values(l):
        a = HEAP.of(l)
        return [C.objs[w] for w in HEAP.words(C.w(a + 16), C.w(a))]

    def keep_u():
        return C.w(HEAP.of(HEAP.statics["keep_u"])) if "keep_u" in HEAP.statics else 0

    def sort_rt(l, rev, key):
        # what compiled code does for l.sort(key=key, reverse=rev) (Gen.key_sort), in a try where
        # the program has one: the actions since its mark run when a raise reaches it
        mark = len(C.unwind)
        try:
            if key is None:
                rt.pys_list_sort_r(l, desc, rev)
                return
            t = rt.pys_list_take(l)
            ks = heap_list([key(x) for x in values(t)])
            rt.pys_list_sort_r(rt.pys_list_keyed(t, ks, 1), "K" + desc, rev)
            rt.pys_list_give(t)
        except (Boom, ValueError):
            if C.eh:
                C.unwind_to(mark)
            raise

    for _ in range(max(1, N // 4)):
        HEAP.reset()
        C.setup()
        C.eh = R.randrange(4) != 0
        # (64 items or more make runs to merge, where items are in the merge buffer alone)
        n = R.choice([0, 1, 2, 3, 5, R.randrange(70), R.randrange(64, 300), R.randrange(64, 300)])
        vals = [R.randrange(max(1, n // R.choice([1, 2, 8]))) for _ in range(n)]
        objs = [SortKey(v) for v in vals]
        inner = [SortKey(R.randrange(30)) for _ in range(R.choice([0, 2, 9, 40]))]
        rev, irev = R.randrange(2), R.randrange(2)
        keyed = R.randrange(3) == 0
        # a comparison count past the last that a sort of n items makes is no event
        top = max(1, n * 9 + len(inner) * 7 + 2)
        plan = [R.randrange(top) if R.randrange(3) else -1, R.randrange(top) if R.randrange(4) == 0 else -1,
                R.randrange(top) if R.randrange(3) == 0 and C.eh else -1]
        if plan[2] >= 0 and R.randrange(2):
            plan[2] = 1 + R.randrange(max(1, n - 1))  # (within the n - 1 comparisons that any sort of n items makes)
        if plan[2] >= 0 and R.randrange(2):
            plan[0] = plan[2] + 1 + R.randrange(len(inner) * 5 + 1)  # (a raise in the nested sort, likely)
        plan = tuple(plan)

        def key(x):
            SORT_STEPS.tick()
            return SortKey(-x.v if x.v % 3 == 0 else x.v)

        def run(sort, grow, nest):
            # one schedule on one implementation: what the outer sort ends with
            global SORT_STEPS
            SORT_STEPS = SortSchedule()
            SORT_STEPS.raise_at, SORT_STEPS.grow_at, SORT_STEPS.nest_at = plan
            SORT_STEPS.grow, SORT_STEPS.nest = grow, nest
            try:
                sort()
                return ("ok",)
            except (Boom, ValueError) as e:
                return (type(e).__name__, str(e))

        py, pin = list(objs), list(inner)

        def py_nest():
            try:
                pin.sort(reverse=bool(irev))
            except Boom:
                pass

        want = run(lambda: py.sort(key=key if keyed else None, reverse=bool(rev)), lambda: py.append(SortKey(-1)), py_nest)
        l, li = heap_list(objs), heap_list(inner)
        outer_u = []

        def rt_nest():
            outer_u.append(keep_u())
            try:
                sort_rt(li, irev, None)
            except Boom:
                pass
            # (an inner sort that ends, by a raise or not, leaves the outer one's record running)
            same("sort-nested-keep_u", keep_u(), outer_u[-1], (n, plan, rev, irev, keyed))

        def grow():
            rt.pys_list_append(l, C.new_obj(SortKey(-1)))

        try:
            got = run(lambda: sort_rt(l, rev, key if keyed else None), grow, rt_nest)
        except rt_heap.Fault as e:
            got = ("Fault", str(e))
        args = (n, plan, rev, irev, keyed, C.eh)
        same("sort-outcome", got, want, args)
        if got[0] == "ok" or C.eh:
            # (CPython's list after it, the same objects in the same order)
            same("sort-items", [id(x) for x in values(l)], [id(x) for x in py], args)
            same("sort-inner-items", [id(x) for x in values(li)], [id(x) for x in pin], args)
        same("sort-unwind-balanced", len(C.unwind), 0, args)
        same("sort-keep_u", keep_u(), 0, args)
        if not C.eh:
            same("sort-no-actions", C.pushed, 0, args)


def check_model():
    # the model itself: each kind of fault that it exists to find is one it raises
    h = rt_heap.Heap(RTRECORDS)
    m = rt_heap.primitives(h)
    c = rt_heap.CSide(h)
    l = c.pys_alloc(31)
    arr = c.pys_alloc_atomic(16)
    raw = c.pys_rt_raw(8)
    m["set"](l, "List.len", 2)
    m["put"](arr, 0, 5)

    def unchecked_sum():
        return rt.span_lo(-MAXI, -MAXI)  # (-MAXI + -MAXI in an @_rt.unchecked function)

    for name, f in [
        ("a read past a block", lambda: m["word"](arr, 3)),
        ("a write past a block", lambda: m["put"](arr, 3, 1)),
        ("a read before a block", lambda: m["word"](arr, -1)),
        ("a read of what nothing wrote", lambda: m["word"](raw, 0)),
        ("a word read as a field", lambda: m["get"](arr, "List.len")),
        ("a field read as a word", lambda: m["word"](l, 0)),
        ("a word field read as an address", lambda: m["getp"](l, "List.len")),
        ("overlapping copy", lambda: m["cpy"](m["offset"](arr, 4), arr, 8)),
        ("a copy of a size below zero", lambda: m["cpy"](arr, l, -8)),
        ("a store that does not fit", lambda: m["put"](arr, 0, 1 << 63)),
        ("a write that changes a sentinel", lambda: m["put"](c.pys_rt_empty_list(), 0, 1)),
        ("unchecked overflow", unchecked_sum),
    ]:
        same("model: " + name, outcome(f)[0], "Fault", ())
    # and what is no fault: one past the end as an address, a copy of nothing anywhere, bytes
    # read of a word, a word read after a block operation wrote it
    for name, f in [
        ("one past the end", lambda: m["at"](arr, 3)),
        ("a copy of nothing", lambda: m["cpy"](m["nil"](), m["nil"](), 0)),
        ("a byte of a word", lambda: m["byte_at"](arr, 0)),
        ("a field after a fill", lambda: (m["fill"](l, 0, 32), m["word"](l, 0))),
        ("the slack byte", lambda: m["byte_at"](arr, 16)),
        ("a sentinel's own bits stored again", lambda: m["put"](c.pys_rt_empty_identity(1), 0, 1)),
    ]:
        same("model: " + name, outcome(f)[0], "ok", ())


def fuzz_str():
    for _ in range(N):
        s = text()
        n = text(n=3)
        st, en = idx(), idx()
        for name, mine, ref in [
            ("find", rt.pys_str_find, lambda: s.find(n, st, en)),
            ("rfind", rt.pys_str_rfind, lambda: s.rfind(n, st, en)),
            ("index", rt.pys_str_index, lambda: s.index(n, st, en)),
            ("rindex", rt.pys_str_rindex, lambda: s.rindex(n, st, en)),
            ("count", rt.pys_str_count, lambda: s.count(n, st, en)),
            ("startswith", rt.pys_str_startswith, lambda: int(s.startswith(n, st, en))),
            ("endswith", rt.pys_str_endswith, lambda: int(s.endswith(n, st, en))),
        ]:
            same(name, outcome(mine, s, n, st, en), outcome(ref), (s, n, st, en))
        same("contains", outcome(rt.pys_str_contains, s, n), outcome(lambda: int(n in s)), (s, n))
        r = text(n=3)
        same("replace", outcome(rt.pys_str_replace, s, n, r), outcome(s.replace, n, r), (s, n, r))
        cs = R.choice([None, text(n=3)])
        for name, mine, ref in [("strip", rt.pys_str_strip, s.strip), ("lstrip", rt.pys_str_lstrip, s.lstrip), ("rstrip", rt.pys_str_rstrip, s.rstrip)]:
            same(name, outcome(mine, s, cs), outcome(ref, cs), (s, cs))
        for name in "isdigit isalpha isalnum isspace isupper islower isascii isdecimal isnumeric istitle".split():
            same(name, outcome(getattr(rt, "pys_str_" + name), s), outcome(lambda: int(getattr(s, name)())), (s,))
        for name in "upper lower swapcase capitalize title casefold".split():
            same(name, outcome(getattr(rt, "pys_str_" + name), s), outcome(getattr(s, name)), (s,))
        sep = R.choice([None, None, text(n=2)])
        m = R.choice([-1, -1, 0, 1, 2, 5])
        same("split", outcome(rt.pys_str_split, s, sep, m), outcome(s.split, sep, m), (s, sep, m))
        same("rsplit", outcome(rt.pys_str_rsplit, s, sep, m), outcome(s.rsplit, sep, m), (s, sep, m))
        keep = R.randrange(2)
        same("splitlines", outcome(rt.pys_str_splitlines, s, keep), outcome(s.splitlines, bool(keep)), (s, keep))
        same("partition", outcome(rt.pys_str_partition, s, n), outcome(s.partition, n), (s, n))
        same("rpartition", outcome(rt.pys_str_rpartition, s, n), outcome(s.rpartition, n), (s, n))
        same("removeprefix", outcome(rt.pys_str_removeprefix, s, n), outcome(s.removeprefix, n), (s, n))
        same("removesuffix", outcome(rt.pys_str_removesuffix, s, n), outcome(s.removesuffix, n), (s, n))
        ts = R.choice([-1, 0, 1, 4, 8, -2**31, -2**31 - 1, 2**31, 2**62])
        same("expandtabs", outcome(rt.pys_str_expandtabs, s, ts), outcome(s.expandtabs, ts), (s, ts))
        parts = [text(n=4) for _ in range(R.randrange(4))]
        same("join", outcome(rt.pys_str_join, n, parts), outcome(n.join, parts), (n, parts))
        # widths count characters: compare on UTF-8 text through its bytes
        w = text(WIDE, 6)
        width = R.randrange(-2, 12)
        fill = R.choice([None, R.choice(WIDE), "ab"])
        for name in "ljust rjust center".split():
            ref = outcome(getattr(w, name), width, fill if fill is not None else " ")
            if ref[0] == "ok":
                ref = ("ok", b(ref[1]))
            same(name, outcome(getattr(rt, "pys_str_" + name), b(w), width, b(fill) if fill is not None else None), ref, (w, width, fill))
        z = R.choice(["", "+", "-"]) + text("12é", 4)
        same("zfill", outcome(rt.pys_str_zfill, b(z), width), ("ok", b(z.zfill(width))), (z, width))
        # and replace("", x) puts x between characters
        x = text(WIDE, 2)
        k = R.choice([-1, 0, 1, 2, 5, 9])
        same("replace", outcome(rt.pys_str_replace, b(w), "", b(x)), ("ok", b(w.replace("", x))), (w, x))
        same("replace_count", outcome(rt.pys_str_replace_count, b(w), "", b(x), k), ("ok", b(w.replace("", x, k))), (w, x, k))


BYTES = b"ab AB-+0\t\n\r\x0b\x0c\x1c\x85_.,lL\x80\xa0\xc3\xa9\xe2\x82\xac\xed\xa0\xf0\xff"


def bt(s):
    # the Pystachy str of a bytes: a character per byte
    return s.decode("latin-1")


def bref(f):
    # CPython's outcome, its bytes (and those in a list or tuple) as Pystachy strs, a str as the
    # UTF-8 a Pystachy str holds (surrogates too), a bool as an int
    r = outcome(f)
    v = r[1]
    if isinstance(v, bytes):
        v = bt(v)
    elif isinstance(v, (list, tuple)) and all(isinstance(x, bytes) for x in v):
        v = type(v)(bt(x) for x in v)
    elif isinstance(v, str) and r[0] == "ok":
        v = v.encode("utf-8", "surrogatepass").decode("latin-1")
    elif isinstance(v, bool):
        v = int(v)
    return (r[0], v)


def data(n=12):
    alpha = b"ab" if R.randrange(3) == 0 else BYTES
    return bytes(R.choice(alpha) for _ in range(R.randrange(n + 1)))


def fuzz_unicode_classification():
    # Exercise runtime.py's UTF-8 traversal separately from its C lookup. The table check
    # regenerates every code point; unicode_audit.py also compares native lookup results.
    check_unicode_table()
    pool = "aZ09é界न\u0301\u0345²½Ⅳ四٩१२𝟘\U0001e4f0\U0002ebf0😀\ud800\udfff\x00"
    for _ in range(N):
        s = text(pool) if R.randrange(2) else "".join(chr(R.randrange(0x110000)) for _ in range(R.randrange(8)))
        raw = s.encode("utf-8", "surrogatepass").decode("latin-1")
        for name in "isalpha isalnum isdecimal isdigit isnumeric".split():
            same(name, outcome(getattr(rt, "pys_str_" + name), raw), outcome(getattr(s, name)), (s,))


CASE_METHODS = "upper lower swapcase capitalize title casefold".split()
CASE_TESTS = "isupper islower istitle".split()


def fuzz_unicode_case():
    # str's case methods on text that is not ASCII: runtime.py's traversal, its Final_Sigma
    # context and its sizes, with CPython's own mappings standing in for runtime.c's lookups
    # (the table check above compares those with every code point; unicode_audit.py the native
    # ones). Characters whose mappings are longer or shorter than they are, in characters and
    # in bytes; cased, titlecase and case-ignorable ones around sigmas; and any code point
    pool = ("aZ0 '.:\u00ad\u0301\u02b0\u2019\u00e9\u00c9\u00df\u1e9e\u0149\u01c4\u01c5\u01c6\u0130\u0131\u017f"
            "\ufb01\ufb03\u0390\u1f88\u1fb3\u2126\u212a\u023a\u2c65\u13a0\uab70\u10d0\u1c90\U00010400\U00010428"
            "\u754c\U0001f600\ud800\udfff\x00")
    sigmas = "\u03a3\u03c3\u03c2aA '.\u0301\u02b0\u01c51\u754c"
    for _ in range(N):
        k = R.randrange(3)
        s = text(pool) if k == 0 else text(sigmas, 8) if k == 1 else "".join(chr(R.randrange(0x110000)) for _ in range(R.randrange(8)))
        raw = s.encode("utf-8", "surrogatepass").decode("latin-1")
        for name in CASE_METHODS:
            same(name, outcome(getattr(rt, "pys_str_" + name), raw),
                 ("ok", getattr(s, name)().encode("utf-8", "surrogatepass").decode("latin-1")), (s,))
        for name in CASE_TESTS:
            same(name, outcome(getattr(rt, "pys_str_" + name), raw), outcome(getattr(s, name)), (s,))
    # bytes that begin no character are kept and are no letters, as the lone surrogates are
    # that CPython's surrogateescape reads them as
    for _ in range(N):
        r = b"".join(R.choice(PIECES + CASE_PIECES) for _ in range(R.randrange(9)))
        s = r.decode("latin-1")
        c = esc(r)
        for name in CASE_METHODS:
            same(name, outcome(getattr(rt, "pys_str_" + name), s), ref_raw(getattr(c, name)), (r,))
        for name in CASE_TESTS:
            same(name, outcome(getattr(rt, "pys_str_" + name), s), outcome(getattr(c, name)), (r,))


def fuzz_bytes():
    # runtime.py's bytes operations against CPython's bytes methods and codecs
    for s, enc, errs in [(b"\xed\xa0\x80\xff", "utf-8", "surrogatepass"), (b"a\xed\xb0\x80b\xed\xa0\x80\xc3 ", "utf-8", "surrogatepass")]:
        # (a later error raises the exception CPython made for the first, which keeps its arguments)
        same("bytes.decode error", erepr(rt.pys_bytes_decode, bt(s), enc, errs), erepr(lambda: s.decode(enc, errs)), (s, enc, errs))
    for s in [bytes((i * 37 + 11) & 255 for i in range(4099)), b"\xff" * 2100 + b"a", b"a" * 2047 + b"\x80"]:
        # (the Latin-1 count of bytes past 0x7F folds its sums every 255 words)
        same("latin-1 decode", wout(rt.pys_rt_latin1_decode, bt(s)), bref(lambda: s.decode("latin-1")), (len(s),))
    for _ in range(N):
        s = data()
        n = data(3)
        st, en = idx(), idx()
        for name in "find rfind index rindex count startswith endswith".split():
            same("bytes." + name, outcome(getattr(rt, "pys_bytes_" + name), bt(s), bt(n), st, en), bref(lambda: getattr(s, name)(n, st, en)), (s, n, st, en))
        same("bytes.contains", outcome(rt.pys_bytes_contains, bt(s), bt(n)), bref(lambda: n in s), (s, n))
        x = R.choice([0, 97, 255, 256, -1, R.randrange(256)])
        same("bytes.has", outcome(rt.pys_bytes_has, bt(s), x), bref(lambda: x in s), (s, x))
        r = data(3)
        same("bytes.replace", outcome(rt.pys_bytes_replace, bt(s), bt(n), bt(r)), bref(lambda: s.replace(n, r)), (s, n, r))
        k = R.choice([-1, 0, 1, 2])
        same("bytes.replace_count", outcome(rt.pys_bytes_replace_count, bt(s), bt(n), bt(r), k), bref(lambda: s.replace(n, r, k)), (s, n, r, k))
        cs = R.choice([None, data(3)])
        for name in "strip lstrip rstrip".split():
            same("bytes." + name, outcome(getattr(rt, "pys_bytes_" + name), bt(s), None if cs is None else bt(cs)), bref(lambda: getattr(s, name)(cs)), (s, cs))
        for name in "isdigit isalpha isalnum isspace isupper islower isascii upper lower swapcase capitalize hex".split():
            same("bytes." + name, outcome(getattr(rt, "pys_bytes_" + name), bt(s)), bref(getattr(s, name)), (s,))
        sep = R.choice([None, None, data(2)])
        m = R.choice([-1, -1, 0, 1, 2, 5])
        same("bytes.split", outcome(rt.pys_bytes_split, bt(s), None if sep is None else bt(sep), m), bref(lambda: s.split(sep, m)), (s, sep, m))
        same("bytes.rsplit", outcome(rt.pys_bytes_rsplit, bt(s), None if sep is None else bt(sep), m), bref(lambda: s.rsplit(sep, m)), (s, sep, m))
        keep = R.randrange(2)
        same("bytes.splitlines", outcome(rt.pys_bytes_splitlines, bt(s), keep), bref(lambda: s.splitlines(bool(keep))), (s, keep))
        for name in "partition rpartition removeprefix removesuffix".split():
            same("bytes." + name, outcome(getattr(rt, "pys_bytes_" + name), bt(s), bt(n)), bref(lambda: getattr(s, name)(n)), (s, n))
        parts = [data(4) for _ in range(R.randrange(4))]
        same("bytes.join", outcome(rt.pys_bytes_join, bt(n), [bt(p) for p in parts]), bref(lambda: n.join(parts)), (n, parts))
        width = R.randrange(-2, 16)
        fill = R.choice([None, data(1) or b"*", b"ab"])
        for name in "ljust rjust center".split():
            same("bytes." + name, outcome(getattr(rt, "pys_bytes_" + name), bt(s), width, None if fill is None else bt(fill)),
                 bref(lambda: getattr(s, name)(width) if fill is None else getattr(s, name)(width, fill)), (s, width, fill))
        z = R.choice([b"", b"+", b"-"]) + s
        same("bytes.zfill", outcome(rt.pys_bytes_zfill, bt(z), width), bref(lambda: z.zfill(width)), (z, width))
        h = "".join(R.choice("0123456789abcdefABCDEF  \tgx") for _ in range(R.randrange(9)))
        same("bytes.fromhex", outcome(rt.pys_bytes_fromhex, h), bref(lambda: bytes.fromhex(h)), (h,))
        xs = [R.choice([0, 65, 255, 256, -1, R.randrange(256)]) for _ in range(R.randrange(4))]
        same("bytes.from_list", outcome(rt.pys_bytes_from_list, xs), bref(lambda: bytes(xs)), (xs,))
        c = R.choice([-1, 0, 3])
        same("bytes.zeros", outcome(rt.pys_bytes_zeros, c), bref(lambda: bytes(c)), (c,))
        frm = data(4)
        to = bytes(R.choice(BYTES) for _ in range(len(frm) if R.randrange(6) else R.randrange(5)))
        same("bytes.maketrans", outcome(rt.pys_bytes_maketrans, bt(frm), bt(to)), bref(lambda: bytes.maketrans(frm, to)), (frm, to))
        tab = R.choice([None, bytes.maketrans(frm, to) if len(frm) == len(to) else bytes(range(256)),
                        bytes(R.randrange(256) for _ in range(256)), data(3)])
        dl = R.choice([None, b"", data(3)])
        same("bytes.translate", outcome(rt.pys_bytes_translate, bt(s), None if tab is None else bt(tab), None if dl is None else bt(dl)),
             bref(lambda: s.translate(tab) if dl is None else s.translate(tab, dl)), (s, tab, dl))
        hs = R.choice([None, ":", "-", "", "::", "é", "€", b":", b"\xff", b"\x00", b"", b"ab"])
        per = R.choice([1, 2, 3, -1, -2, -3, 0, 7, 2147483647, -2147483648, 2147483648, -2147483649])
        same("bytes.hex_sep", outcome(rt.pys_bytes_hex_sep, bt(s), None if hs is None else bt(hs) if isinstance(hs, bytes) else b(hs),
                                      1 if isinstance(hs, str) else 0, per),
             bref(lambda: s.hex(bytes_per_sep=per) if hs is None else s.hex(hs, per)), (s, hs, per))
        enc = R.choice(["utf-8", "UTF8", "latin-1", "iso-8859-1", "ascii", "us-ascii", "nope"])
        errs = R.choice(["strict", "replace", "ignore", "backslashreplace", "surrogateescape", "surrogatepass", "xmlcharrefreplace", "nope"])
        same("bytes.decode", wout(rt.pys_bytes_decode, bt(s), enc, errs), bref(lambda: s.decode(enc, errs)), (s, enc, errs))
        same("bytes.decode error", erepr(rt.pys_bytes_decode, bt(s), enc, errs), erepr(lambda: s.decode(enc, errs)), (s, enc, errs))
        t = "".join(R.choice("aé€\U0001d11e \udc80\udcff\ud800'\"\\") for _ in range(R.randrange(6)))
        p = t.encode("utf-8", "surrogatepass").decode("latin-1")
        same("str.encode", wout(rt.pys_str_encode, p, enc, errs), bref(lambda: t.encode(enc, errs)), (t, enc, errs))
        same("str.encode error", erepr(rt.pys_str_encode, p, enc, errs), erepr(lambda: t.encode(enc, errs)), (t, enc, errs))
        # the Latin-1 codec's own loops (runtime.c's Latin-1 files use them): longer texts, runs
        # below 0x80 between the bytes above it, and now and then a character past U+00FF
        lat = bytes(R.choice(b"ab \n'\x7f\x80\xe9\xff") for _ in range(R.randrange(40)))
        same("latin-1 decode", wout(rt.pys_rt_latin1_decode, bt(lat)), bref(lambda: lat.decode("latin-1")), (lat,))
        w = "".join(R.choice("ab \n'\x7f\x80\xe9\xff" if R.randrange(12) else "\u0100\u20ac\U0001d11e\ud800\udcff") for _ in range(R.randrange(40)))
        p = w.encode("utf-8", "surrogatepass").decode("latin-1")
        same("latin-1 encode", wout(rt.pys_rt_latin1_encode, p), bref(lambda: w.encode("latin-1")), (w,))
        same("latin-1 encode error", erepr(rt.pys_rt_latin1_encode, p), erepr(lambda: w.encode("latin-1")), (w,))


def utf8_chunk_ref(data, final, nl):
    # CPython's decoding of a UTF-8 file's chunk (runtime.py's pys_rt_utf8_chunk): its incremental
    # decoder, within IncrementalNewlineDecoder where nl's bit 1 says (bit 2: translated), a \r
    # waiting from the chunk before where bit 0 says; the text's length, the \r it keeps waiting
    # and the bytes it keeps, or repr() of its UnicodeDecodeError
    dec = codecs.getincrementaldecoder("utf-8")()
    if nl & 2:
        dec = io.IncrementalNewlineDecoder(dec, bool(nl & 4))
        dec.setstate((b"", nl & 1))
    try:
        text = dec.decode(data, bool(final))
    except UnicodeDecodeError as e:
        return ("error", repr(e))
    state = dec.getstate()
    return (len(text), state[1] & 1 if nl & 2 else 0, len(state[0]))


def fuzz_utf8_chunk():
    # runtime.c's feed checks a UTF-8 file's chunks with runtime.py's pys_rt_utf8_chunk, and a
    # failed one raises pys_rt_utf8_fail's error: against CPython's decoders, bytes of characters
    # of every length, cut and broken ones, runs of ASCII for the word-at-a-time test, \r and \n,
    # also within a word and across words
    parts = [b"a", b"z", b"\r", b"\n", b"\r\n", b"abcdefghij", b"\xc3\xa9", b"\xe2\x82\xac", b"abcdefg\r\nhi", b"0123456\xc3\xa9",
             b"\xf0\x9d\x84\x9e", b"\xc3", b"\xe2\x82", b"\xf0\x9d\x84", b"\xf0", b"\x80", b"\xbf", b"\xc0\x80", b"\xc1", b"\xf5",
             b"\xff", b"\xed\xa0\x80", b"\xe0\x80", b"\xf4\x90\x80\x80", b"\xf0\x8f", b"\xef\xbf\xbf", b"\xf4\x8f\xbf\xbf",
             b"\xc2\x80", b"\xdf\xbf", b"\xc2\xc0"]
    def check(data, final, nl):
        r = outcome(rt.pys_rt_utf8_chunk, rt.str_bytes(bt(data)), len(data), final, nl)
        if r[0] == "ok" and r[1] < 0:
            got = ("error", erepr(rt.pys_rt_utf8_fail, rt.str_bytes(bt(data)), len(data), -1 - r[1]))
        elif r[0] == "ok":
            got = (r[1] >> 3, r[1] >> 2 & 1, r[1] & 3)
        else:
            got = r
        same("utf8 chunk", got, utf8_chunk_ref(data, final, nl), (data, final, nl))

    for _ in range(4 * N):
        k = R.randrange(60) if R.randrange(4) == 0 else R.randrange(12)  # (long ones: errors and cut characters many words in)
        data = b"".join(R.choice(parts[:12] if R.randrange(3) else parts) for _ in range(k))
        if R.randrange(4) == 0:
            data = b"x" * R.randrange(20) + data
        check(data, R.randrange(2), R.choice([0, 2, 3, 6, 7]))
    # every pair of bytes, and every lead byte past ASCII with every second byte and a third, in a word
    # that the table reads, at the end of the bytes or before more
    for b0 in range(256):
        for b1 in range(256):
            check(bytes([b0, b1]) + b"abcdefg", 1, 0)
            if b0 >= 0xE0 and b0 < 0xF5 and b1 & 0xC0 == 0x80 and R.randrange(4) == 0:
                for b2 in (0x41, 0x80, 0x8F, 0x90, 0x9F, 0xA0, 0xBF, 0xC0):
                    check(b"xyz" + bytes([b0, b1, b2]) + b"\x80\x80abc", 1, 0)
                    check(b"xyzabcd" + bytes([b0, b1, b2]), 0, 0)


def num():
    k = R.randrange(4)
    if k == 0:
        return R.randrange(-30, 31)
    if k == 1:
        return R.randrange(-(1 << 20), 1 << 20)
    return R.randrange(-(1 << 62), 1 << 62)


def fits(r):
    return r[0] != "ok" or -MAXI - 1 <= r[1] <= MAXI


def fuzz_math():
    for _ in range(N):
        a, c = num(), num()
        q = R.randrange(3037000500 >> R.randrange(32))  # up to the root of 2**63: squares, where the float root can fall short
        for name, mine, ref, args in [
            ("gcd", rt.pys_m_gcd, math.gcd, (a, c)),
            ("lcm", rt.pys_m_lcm, math.lcm, (a, c)),
            ("isqrt", rt.pys_m_isqrt, math.isqrt, (a,)),
            ("isqrt", rt.pys_m_isqrt, math.isqrt, (q * q + R.choice([-1, 0, 1]),)),
            ("factorial", rt.pys_m_factorial, math.factorial, (R.randrange(-2, 21),)),
            ("comb", rt.pys_m_comb, math.comb, (R.randrange(-2, 70), R.randrange(-2, 40))),
            ("perm", rt.pys_m_perm, math.perm, (R.randrange(-2, 30), R.randrange(-2, 15))),
        ]:
            want = outcome(ref, *args)
            if fits(want):  # beyond 64 bits the compiled code raises OverflowError (the differential tests check it)
                same(name, outcome(mine, *args), want, args)
        xs = [real() for _ in range(R.randrange(12))]
        if R.randrange(3) == 0:  # cancellation: the items negated, some halved or one ulp off
            xs += [-x * R.choice([1.0, 0.5, 1.0000000000000002]) for x in xs]
            R.shuffle(xs)
        same("fsum", bits(outcome(rt.pys_m_fsum, xs)), bits(outcome(math.fsum, xs)), (xs,))
        start = real()
        same("sum-float", bits(outcome(rt.pys_sum_float, xs, start)), bits(outcome(sum, xs, start)), (xs, start))
        same("sum-int-start", bits(outcome(rt.pys_sum_float_int, xs, a)),
             bits(outcome(lambda: float(sum(xs, a)))), (xs, a))
        ns = [R.choice([0, 0, 0, 1, -1, a, c, num()]) for _ in range(R.randrange(9))]
        same("any", outcome(rt.pys_any, ns), ("ok", int(any(ns))), (ns,))
        same("all", outcome(rt.pys_all, ns), ("ok", int(all(ns))), (ns,))
        same("sum-ints-float", bits(outcome(rt.pys_sum_int_float, ns, start)), bits(outcome(sum, ns, start)), (ns, start))
        for name, mine, ref in [("degrees", rt.pys_m_degrees, math.degrees), ("radians", rt.pys_m_radians, math.radians)]:
            same(name, bits(outcome(mine, start)), bits(outcome(ref, start)), (start,))
        other, rel, ab = real(), real(), real()
        same("isclose", outcome(rt.pys_m_isclose, start, other, rel, ab),
             outcome(lambda: int(math.isclose(start, other, rel_tol=rel, abs_tol=ab))), (start, other, rel, ab))
        same("prod", bits(outcome(rt.pys_m_prod_float, xs, 1.5)), bits(outcome(lambda: math.prod(xs, start=1.5))), (xs,))
        ns = [R.randrange(-1000, 1001) for _ in range(R.randrange(7))]
        st = R.choice([1, -1, a])
        want = outcome(lambda: math.prod(ns, start=st))
        if fits(want):
            same("prod", outcome(rt.pys_m_prod_int, ns, st), want, (ns, st))


def wide():
    # an int for pow() and round(): the ends of the 64-bit range, small ones, anything between
    k = R.randrange(6)
    if k == 0:
        return R.choice([0, 1, -1, 2, -2, MAXI, -MAXI - 1, MAXI - 1, -MAXI, 1 << 62, -(1 << 62), 10**18, -(10**18),
                         5 * 10**18, -5 * 10**18, 5 * 10**18 + 1, -5 * 10**18 - 1])
    if k == 1:
        return R.randrange(-100, 101)
    if k == 2:
        return R.randrange(-MAXI - 1, MAXI + 1)
    return R.randrange(-(1 << R.randrange(1, 64)), 1 << R.randrange(1, 64))


def coords(n):
    # coordinates for hypot and dist: around one exponent, among the subnormals, or anything
    k = R.randrange(6)
    if k == 0:
        e = R.randrange(-1074, 1021)
        return [math.ldexp(R.random() - 0.5, e + R.randrange(-3, 4)) for _ in range(n)]
    if k == 1:
        return [math.ldexp(R.random() - 0.5, R.randrange(-1074, -1015)) for _ in range(n)]
    return [real() for _ in range(n)]


def fuzz_numeric():
    # hypot, dist and fma by their bits; pow(a, b, m), round(x, n) and the int sum where CPython's
    # result is a 64-bit int (past it the compiled code raises OverflowError)
    for _ in range(N):
        x, y, z = real(), real(), real()
        same("hypot", bits(outcome(rt.pys_m_hypot, x, y)), bits(outcome(math.hypot, x, y)), (x, y))
        n = R.randrange(9)
        p = coords(n)
        q = coords(n if R.randrange(10) else R.randrange(9))
        same("hypot-list", bits(outcome(rt.pys_m_hypot_list, p)), bits(outcome(math.hypot, *p)), (p,))
        same("dist", bits(outcome(rt.pys_m_dist, p, q)), bits(outcome(math.dist, p, q)), (p, q))
        if hasattr(math, "fma"):  # (Python 3.13)
            same("fma", bits(outcome(rt.pys_m_fma, x, y, z)), bits(outcome(math.fma, x, y, z)), (x, y, z))
        a, e, m = wide(), wide(), wide()
        same("idiv", bits(outcome(rt.pys_idiv, a, m)), bits(outcome(lambda: a / m)), (a, m))
        want = outcome(lambda: a // m)
        if not fits(want):  # MIN // -1 overflows, but MIN % -1 is zero.
            want = ("OverflowError", "integer result does not fit in 64 bits")
        same("floordiv", outcome(rt.pys_floordiv, a, m), want, (a, m))
        same("mod", outcome(rt.pys_mod, a, m), outcome(lambda: a % m), (a, m))
        same("bit_length", outcome(rt.pys_int_bit_length, a), outcome(int.bit_length, a), (a,))
        same("bit_count", outcome(rt.pys_int_bit_count, a), outcome(int.bit_count, a), (a,))
        if R.randrange(3) == 0:
            e = R.randrange(-5, 6)
        same("powmod", outcome(rt.pys_powmod, a, e, m), outcome(pow, a, e, m), (a, e, m))
        places = R.randrange(-22, 3)
        want = outcome(round, a, places)
        if fits(want):
            same("round-int", outcome(rt.pys_round_int, a, places), want, (a, places))
        ns = [wide() for _ in range(R.randrange(6))]
        if all(-MAXI - 1 <= t <= MAXI for t in itertools.accumulate(ns, initial=e)):
            same("sum-int", outcome(rt.pys_sum_int, ns, e), outcome(sum, ns, e), (ns, e))


def real():
    # a float for fsum and prod: specials, small ints (exact sums, ties), anything in range
    k = R.randrange(8)
    if k == 0:
        return R.choice([0.0, -0.0, 5e-324, 2.2250738585072014e-308, 1.7976931348623157e308, -1.7976931348623157e308,
                         1e16, 1.0, math.inf, -math.inf, math.nan])
    if k == 1:
        return float(R.randrange(-1000, 1001))
    if k == 2:
        return math.ldexp(R.random() - 0.5, R.randrange(-1074, 1025))
    return (R.random() - 0.5) * 2.0 ** R.randrange(-60, 60)


def bits(r):
    # a float outcome by its bits, so that a nan or a zero's sign compares
    return (r[0], r[1].hex()) if r[0] == "ok" else r


M64 = (1 << 64) - 1


def fnv(s):
    # the dict hash of runtime.c before it moved: FNV-1a, then h ^ h >> 29, over unsigned 64 bits
    h = 1469598103934665603
    for c in s.encode("latin-1"):
        h = ((h ^ c) * 1099511628211) & M64
    return h ^ h >> 29


def mix(k):
    h = k & M64
    h = ((h ^ h >> 30) * 0xBF58476D1CE4E5B9) & M64
    return h ^ h >> 31


def conv_float():
    # a float for the conversions to an int: every bit pattern, halves, and the ends of the ranges
    # where a float is whole (2**52, 2**53) and where an int has 64 bits (2**63)
    k = R.randrange(7)
    if k == 0:
        return struct.unpack("<d", struct.pack("<Q", R.getrandbits(64)))[0]
    if k == 1:
        return R.choice([0.0, -0.0, 0.5, -0.5, 1.5, 2.5, -1.5, -2.5, 0.49999999999999994, -0.49999999999999994, math.inf, -math.inf, math.nan,
                         2.0**52, 2.0**52 + 1, 2.0**53, -(2.0**53), 2.0**63, -(2.0**63), 2.0**63 - 1024, -(2.0**63) - 2048, 2.0**64, 5e-324])
    if k == 2:
        return (R.randrange(-(10**6), 10**6) + 0.5) * R.choice([1.0, 2.0 ** R.randrange(12)])
    if k == 3:
        return float(R.getrandbits(R.randrange(1, 66))) * R.choice([1, -1])
    if k == 4:
        return math.ldexp(R.random() + 0.5, R.randrange(48, 66)) * R.choice([1, -1])
    if k == 5:
        return float(R.randrange(-(1 << 54), 1 << 54)) + R.choice([0.0, 0.25, 0.5, 0.75])
    return R.uniform(-1000.0, 1000.0)


def fuzz_float_int():
    # int(x), round(x), math.floor, math.ceil and math.trunc of a float, whose result past 64
    # bits is OverflowError here; x / y; and the exact order of an int and a float
    past = ("OverflowError", "float too large for a 64-bit int")
    for _ in range(N):
        x = conv_float()
        for name, f, g in (("f2i", rt.pys_f2i, int), ("round", rt.pys_round, round), ("floor", rt.pys_floor, math.floor),
                           ("ceil", rt.pys_ceil, math.ceil), ("trunc", rt.pys_m_trunc, math.trunc)):
            want = outcome(g, x)
            if not fits(want):
                want = past
            same(name, outcome(f, x), want, (x,))
        y = conv_float()
        same("fdiv", bits(outcome(rt.pys_fdiv, x, y)), bits(outcome(lambda: x / y)), (x, y))
        i = wide() if R.randrange(3) else int(x) + R.randrange(-2, 3) if math.isfinite(x) and abs(x) < 2.0**63 else wide()
        i = max(-MAXI - 1, min(MAXI, i))
        same("cmp_if", rt.pys_cmp_if(i, x), 2 if x != x else -1 if i < x else 1 if i > x else 0, (i, x))
        same("isfinite", rt.pys_m_isfinite(x), int(math.isfinite(x)), (x,))
        same("isinf", rt.pys_m_isinf(x), int(math.isinf(x)), (x,))
        same("isnan", rt.pys_m_isnan(x), int(math.isnan(x)), (x,))
        same("copysign", rt.pys_m_copysign(x, y).hex(), math.copysign(x, y).hex(), (x, y))


def check_shifts():
    for n in [-MAXI - 1, -1, *range(66), MAXI]:
        operands = {0, 1, -1, MAXI, -MAXI - 1}
        if 0 <= n < 64:
            lo, hi = (-MAXI - 1) >> n, MAXI >> n
            operands.update((lo - 1, lo, lo + 1, hi - 1, hi, hi + 1))
        for a in operands:
            if -MAXI - 1 <= a <= MAXI:
                # Beyond 63 bits only zero fits; cap the reference shift to avoid a giant int.
                want = outcome(lambda: a << min(n, 64))
                if not fits(want):
                    want = ("OverflowError", "integer result does not fit in 64 bits")
                same("shl", outcome(rt.pys_shl, a, n), want, (a, n))
                same("shr", outcome(rt.pys_shr, a, n), outcome(lambda: a >> n), (a, n))


def fuzz_hash():
    for _ in range(N):
        k = R.choice([num(), R.randrange(-(1 << 63), 1 << 63)])
        same("hash_int", rt.pys_hash_int(k) & M64, mix(k), (k,))
        s = b(text(WIDE + ASCII, 10))
        same("hash_str", rt.pys_hash_str(s) & M64, fnv(s), (s,))


def fmt_float(m, ty, prec, alt):
    # runtime.c's pys_fmt_float (snprintf, or Ryu) writes what CPython's float formatting writes for |x|
    return format(m, ("#" if alt else "") + (f".{prec}" if prec >= 0 else "") + (chr(ty) if ty else ""))


rt.pys_fmt_float = fmt_float


def text_len(s):
    # runtime.c's pys_text_len, which ulen calls: the characters as u8char (uchar) reads them
    n, i, k = len(s), 0, 0
    while i < n:
        i += 1 if ord(s[i]) < 128 else rt.uchar(s, i, n) & 7
        k += 1
    return k


rt.pys_text_len = text_len


def spec():
    # a random format spec, mostly well-formed
    parts = []
    if R.randrange(3) == 0:
        parts.append(R.choice(["", "*", "0", "é", "€", " "]) + R.choice("<>=^"))
    for opts, k in [("+- ", 4), ("z", 6), ("#", 4), ("0", 4)]:
        if R.randrange(k) == 0:
            parts.append(R.choice(opts))
    if R.randrange(2) == 0:
        parts.append(str(R.choice([0, 1, 5, 12, 30])))
    if R.randrange(5) == 0:
        parts.append(R.choice(",_"))
    if R.randrange(3) == 0:
        parts.append("." + str(R.choice([0, 1, 3, 10, 17])))
    if R.randrange(2) == 0:
        parts.append(R.choice("bcdoxXneEfFgGs%a"))
    elif R.randrange(8) == 0:
        parts.append(R.choice(["\x00", " ", "\t", "é", "𝄞", "\x7f"]))  # types CPython escapes or rejects
    s = "".join(parts)
    if R.randrange(40) == 0:
        s = s + R.choice(["x", "1", ".", ",,", "_,", "a" * 600 + "x", "<\x005"])  # malformed, long, NUL inside
    return s


def fuzz_format():
    for _ in range(N):
        sp = spec()
        v = R.choice([0, 1, -1, 7, -42, 255, 1000000, R.randrange(-(1 << 63), 1 << 63), 0x10FFFF + 1])
        for name, mine, cpy in [
            ("format_int", lambda: rt.pys_format_int(v, 0, b(sp)), lambda: format(v, sp)),
            ("format_bool", lambda: rt.pys_format_int(int(v != 0), 1, b(sp)), lambda: format(v != 0, sp)),
        ]:
            if name == "format_bool" and sp == "":
                continue  # format(True, "") is str(True), decided before pys_format_int
            same(name, outcome(mine), ref(cpy), (v, sp))
        x = R.choice([0.0, -0.0, 1.5, -2.5, 1e16, 1.0e-5, 123456.789, -0.0004, float("inf"), float("nan"), R.uniform(-1e6, 1e6)])
        same("format_float", outcome(rt.pys_format_float, x, b(sp)), ref(lambda: format(x, sp)), (x, sp))
        t = text(WIDE, 6)
        same("format_str", outcome(rt.pys_format_str, b(t), b(sp)), ref(lambda: format(t, sp)), (t, sp))


def fuzz_search():
    # A maximum is not permission to read the rest of the input: the dense
    # reservation may call the full counting helper only for unlimited work.
    # Record just the count ranges; splitting and its result are still real.
    count, reserve = rt.pys_str_count, rt.split_reserve
    spans = []
    reserved = []

    def measured(s, sep, lo, hi):
        spans.append(hi - lo)
        return count(s, sep, lo, hi)

    def reservation(out, size):
        reserved.append(size)
        reserve(out, size)

    rt.pys_str_count = measured
    rt.split_reserve = reservation
    try:
        pocket = "," * 64
        space = "x" * 130976
        for name, s, sep, limit, dense in [
            ("dense", "," * 4096, ",", -1, 1), ("nonrestrictive", "," * 4096, ",", 4096, 1),
            ("dense chunks", ",x" * 40000, ",", -1, 1),
            ("limited", "," * 4096, ",", 128, 0), ("short", "," * 4095, ",", -1, 0),
            ("dense prefix", "," * 4000 + "x" * 96, ",", -1, 0),
            ("dense ends", "," * 64 + "x" * 3968 + "," * 64, ",", -1, 0),
            ("sparse head", "x" * 96 + "," * 4000, ",", -1, 0),
            ("multi-byte separator", "," * 4096, ",,", -1, 0),
            ("three pockets", pocket + space + pocket + space + pocket, ",", -1, 0),
        ]:
            spans.clear()
            reserved.clear()
            same("split count result " + name, rt.pys_str_split(s, sep, limit) == s.split(sep, limit), True, ())
            same("split reservation " + name, reserved, [s.count(sep) + 1] if dense else [], ())
            budget = (len(s) if dense else 32768 if name == "three pockets" else 0) + 192
            same("split count budget " + name, sum(spans) <= budget and max(spans, default=0) <= 32768, True, ())
    finally:
        rt.pys_str_count = count
        rt.split_reserve = reserve
    # long needles in repetitive text, where search() gives up its candidate checks for memmem;
    # first a needle right after each number of failed candidates, around the cutover
    for pre in range(40):
        h = "a" * pre + "a" * 10 + "b" + "ab" * 3
        n = "a" * 10 + "b"
        same("find", outcome(rt.pys_str_find, h, n, 0, len(h)), outcome(h.find, n), (h, n))
        same("count", outcome(rt.pys_str_count, h, n, 0, len(h)), outcome(h.count, n), (h, n))
    for _ in range(N // 10):
        unit = "".join(R.choice("ab") for _ in range(R.randrange(1, 4)))
        h = unit * R.randrange(1, 120) + text("ab", 6)
        n = R.choice([h[R.randrange(len(h)) :][: R.randrange(1, 40)], "a" * R.randrange(5, 30) + "b", text("ab", 20)])
        st, en = R.choice([0, 0, 3, -50]), R.choice([len(h), len(h), len(h) - 2, 200])
        for name, mine, ref in [
            ("find", rt.pys_str_find, lambda: h.find(n, st, en)),
            ("rfind", rt.pys_str_rfind, lambda: h.rfind(n, st, en)),
            ("count", rt.pys_str_count, lambda: h.count(n, st, en)),
        ]:
            same(name, outcome(mine, h, n, st, en), outcome(ref), (h, n, st, en))
        same("split", outcome(rt.pys_str_split, h, n, -1), outcome(h.split, n), (h, n))
        same("replace", outcome(rt.pys_str_replace, h, n, "X"), outcome(h.replace, n, "X"), (h, n))
    # HTML-like text: a candidate at each "<", most of them failing, between many occurrences, so
    # count, replace and split go on with memmem once the failures turn out dense
    tags = ["<span>", "</span>", "<b>", "</b>", "<br>", "x", "yz", " "]
    for _ in range(N // 10):
        h = "".join(R.choice(tags) for _ in range(R.randrange(1, 80)))
        n = R.choice(["</span>", "</b>", "<", "</", "span>", "<b>x", "</span><", "<i>"])
        st, en = R.choice([0, 0, 5, -30]), R.choice([len(h), len(h), len(h) - 3, 100])
        for name, mine, ref in [
            ("find", rt.pys_str_find, lambda: h.find(n, st, en)),
            ("count", rt.pys_str_count, lambda: h.count(n, st, en)),
        ]:
            same(name, outcome(mine, h, n, st, en), outcome(ref), (h, n, st, en))
        m = R.choice([-1, -1, 3])
        same("split", outcome(rt.pys_str_split, h, n, m), outcome(h.split, n, m), (h, n, m))
        same("replace", outcome(rt.pys_str_replace, h, n, "X"), outcome(h.replace, n, "X"), (h, n))
    # dense failing candidates first, so memmem takes over at once for a stretch of d bytes
    # (reach()): an occurrence at each place around its end, alone or d bytes after another, at
    # the end of the text or not
    for n in ["</p>", "</span>", "</"]:
        d = rt.reach(0, 0, len(n))  # (so the cases follow its formula)
        for head in ["<x" * 3, "<" * 40]:
            for p in range(d - 40, d + 10):
                for h in [head + "y" * p + n, head + "y" * 5 + n + "y" * p + n + "<y" * 3, head + "y" * p + n + "y" * 9 + n]:
                    same("find", outcome(rt.pys_str_find, h, n, 0, len(h)), outcome(h.find, n), (h, n))
                    same("count", outcome(rt.pys_str_count, h, n, 0, len(h)), outcome(h.count, n), (h, n))
                    same("split", outcome(rt.pys_str_split, h, n, -1), outcome(h.split, n), (h, n))
                    same("replace", outcome(rt.pys_str_replace, h, n, "X"), outcome(h.replace, n, "X"), (h, n))
    # longer text: runs of dense failing candidates and of sparse ones, so memmem's stretches (300
    # bytes and more) end at random places, often around an occurrence, and the candidates are
    # counted again; runs of a byte and single ones, for count's two ways with one byte
    for _ in range(N // 40):
        n = R.choice(["</p>", "</", "<p>x", "</table-of-contents>", "<", "y"])
        parts = []
        for _ in range(R.randrange(1, 6)):
            parts.append(R.choice(["<x", "<p", "<", "</", "y"]) * R.randrange(60))
            parts.append(R.choice(["y", "z", "yz<"]) * R.randrange(400))
            parts.append(R.choice([n, n, n[:-1], "<"]))
        h = "".join(parts)
        st, en = R.choice([0, 0, R.randrange(300)]), R.choice([len(h), len(h), R.randrange(len(h) + 1)])
        for name, mine, ref in [
            ("find", rt.pys_str_find, lambda: h.find(n, st, en)),
            ("count", rt.pys_str_count, lambda: h.count(n, st, en)),
        ]:
            same(name, outcome(mine, h, n, st, en), outcome(ref), (h, n, st, en))
        same("contains", outcome(rt.pys_str_contains, h, n), outcome(lambda: int(n in h)), (h, n))
        m = R.choice([-1, -1, 5])
        same("split", outcome(rt.pys_str_split, h, n, m), outcome(h.split, n, m), (h, n, m))
        same("replace", outcome(rt.pys_str_replace, h, n, "X"), outcome(h.replace, n, "X"), (h, n))


def fuzz_replace():
    # replace past the 65,536 occurrences replaced() lists before it weighs them: dense ones
    # counted and copied as they are found, sparse ones listed on, and texts that change between
    # the two, with a count that stops before, at or after each place the way changes
    def check(h, n, r, k):
        h, n, r = b(h), b(n), b(r)
        same("replace", outcome(rt.pys_str_replace_count, h, n, r, k), outcome(h.replace, n, r, k), (len(h), n, r, k))

    cap = 65536
    for g in [0, 1, 15, 16, 17]:  # an occurrence every g + 1 bytes: dense up to 16
        for i, k in enumerate([-1, cap - 1, cap, cap + 1, 2 * cap + 3]):
            check(("*" + "y" * g) * (cap + 40) + "end", "*", ["", "_", ";;", "é", "XYZ"][(i + g) % 5], k)
    check("*" * cap, "*", "_", -1)  # exactly the listed ones, none left to count
    check("*" * (cap + 2), "*", "_", cap + 1)  # one more left than count lets go
    for n, unit in [("ab", "aba"), ("</p>", "</p><"), ("aab", "aaab")]:  # failed candidates
        for k in [-1, cap + 5]:
            check(unit * (cap + 40), n, "_", k)
    check("a," * (cap + 7), ",", ";", -1)
    # dense, but failed candidates costlier than the bytes they pass, so the rest is listed (DNA's
    # "CA" in ACG, and a run of the needle's first byte after a dense prefix), and cheap ones
    for k, n in [(3, "CA"), (4, "GA"), (2, "CAC")]:
        dna = "".join(R.choice("ACGT"[:k]) for _ in range(1100000))
        for c in [-1, cap + 1, R.randrange(cap, dna.count(n) + 2)]:
            check(dna, n, R.choice(["", "#", "<n>"]), c)
    for n in ["ab", "a" * 15 + "b", "é" * 3 + "è"]:
        for c in [-1, cap + 1, 70000, 70001]:
            check(n * 70000 + n[0] * 30000 + n, n, "_", c)
    for n, unit in [("aa", "a"), ("aaa", "a"), ("abab", "ab")]:  # needles that overlap themselves
        for c in [-1, cap + 1]:
            check(unit * (3 * cap * len(n) + 7), n, "-", c)
    for c in [-1, cap + 1, 140000]:
        check("ab" * 70000 + ("a" * 40 + "ab") * 300 + "ab" * 100000, "ab", "Z", c)
        check(("ab" + "y" * 13 + "ab" + "y" * 12 + "a") * 40000, "ab", "", c)
    for n, r in [("ab", "X"), ("é", ""), ("</p>", "\n"), ("aa", "b"), ("𝄞", "→")]:
        for k in [-1, cap + 1]:
            check((n + "y") * (cap + 40) + n[:-1], n, r, k)
    for _ in range(max(2, N // 2500)):
        n = R.choice(["*", ",", "ab", "\r\n", "é", "𝄞", "</p>", "aa"])
        r = R.choice(["", "_", ";;", "XYZ", "é", "\n", n])
        parts = []
        while len(parts) < 3 or R.randrange(3):
            gap = R.choice(["", "y", "é", "yz" * R.randrange(8), "y" * R.randrange(17, 80), "a", "a" * R.randrange(40)])
            parts.append((n + gap) * R.randrange(1, 70000))
        h = "".join(parts)
        k = R.choice([-1, -1, cap - 1, cap, cap + 1, 3 * cap, R.randrange(h.count(n) + 2)])
        check(h, n, r, k)


# Pieces of raw text: ASCII, whole UTF-8 characters, and bytes that begin no character as
# runtime.c's u8char reads them (a lone continuation, an overlong lead, a cut sequence, an
# overlong form, one above U+10FFFF), which Pystachy reads unchecked from files and stdin. CPython
# decodes such bytes with surrogateescape to one lone surrogate each, as its stdin does in UTF-8
# mode. No encoded surrogate (ED A0..BF): Pystachy reads those as one character, CPython as three
PIECES = [b"a", b"Z", b" ", b"\t", b"0", "é".encode(), "€".encode(), "𝄞".encode(), b"\x80", b"\xbf", b"\xc1\xbf",
          b"\xc0\xaf", b"\xe2\x82", b"\xf0\x9f\x98", b"\xe0\x80\xaf", b"\xf4\x90\x80\x80", b"\xf5", b"\xff", "\ud7ff".encode()]


CASE_PIECES = [x.encode() for x in "\u03a3 \u03c3 \u00df \u00e9 \u00c9 \u01c5 \u0130 \ufb03 \u0301 A b '".split(" ")] + [b" "]


def raw(n=8):
    return b"".join(R.choice(PIECES) for _ in range(R.randrange(n + 1)))


def esc(r):
    # CPython's str of raw bytes r
    return r.decode("utf-8", "surrogateescape")


def ref_raw(f):
    # CPython's outcome, with the text of its result or message as the bytes it writes. A byte
    # that begins no character is its own code point in Pystachy (ord() of it), U+DC00 + it in
    # CPython: an unknown presentation type's message shows that code point
    r = outcome(f)
    if not isinstance(r[1], str):
        return r
    return (r[0], re.sub(r"code '\\xdc([89a-f][0-9a-f])'", r"code '\\x\1'", r[1]).encode("utf-8", "surrogateescape").decode("latin-1"))


def fuzz_malformed():
    # widths, precision, fill characters, zfill, expandtabs and presentation types count
    # characters as len() does (#29)
    for _ in range(N):
        r = raw()
        s = r.decode("latin-1")
        c = esc(r)
        width = R.randrange(-2, 12)
        f = R.choice([None, b"*", "é".encode(), b"\x80", b"\xc1", b"\xe2\x82", b"ab"])
        for name in "ljust rjust center".split():
            same(name, outcome(getattr(rt, "pys_str_" + name), s, width, f.decode("latin-1") if f is not None else None),
                 ref_raw(lambda: getattr(c, name)(width, esc(f) if f is not None else " ")), (r, width, f))
        same("zfill", outcome(rt.pys_str_zfill, s, width), ref_raw(lambda: c.zfill(width)), (r, width))
        ts = R.choice([0, 1, 4, 8])
        same("expandtabs", outcome(rt.pys_str_expandtabs, s, ts), ref_raw(lambda: c.expandtabs(ts)), (r, ts))
        sp = spec()
        same("format_str", outcome(rt.pys_format_str, s, b(sp)), ref_raw(lambda: format(c, sp)), (r, sp))
        rs = raw(3)  # a spec of raw bytes: a fill, a type, or neither
        same("format_int", outcome(lambda: rt.pys_format_int(5, 0, rs.decode("latin-1"))), ref_raw(lambda: format(5, esc(rs))), (rs,))
        same("format_str", outcome(rt.pys_format_str, s, rs.decode("latin-1")), ref_raw(lambda: format(c, esc(rs))), (r, rs))


def ascii_raw(r):
    # Independently decode one UTF-8 character through CPython's codec, accepting encoded
    # surrogates. Where no character starts, runtime.c's u8char treats the byte as its code
    # point. ascii() transforms repr's non-ASCII only: quotes, controls and backslashes stay.
    out = []
    i = 0
    while i < len(r):
        c = chr(r[i])
        n = 1
        if r[i] >= 128:
            for k in (2, 3, 4):
                try:
                    decoded = r[i : i + k].decode("utf-8", "surrogatepass")
                except UnicodeDecodeError:
                    continue
                if len(decoded) == 1:
                    c, n = decoded, k
                    break
        out.append(c.encode("ascii", "backslashreplace").decode("ascii"))
        i += n
    return "".join(out)


def fuzz_ascii():
    # Raw repr bytes include every escape width, valid surrogate sequences, overlong and
    # truncated sequences, invalid continuations, NULs, and runs with no escaping required.
    boundaries = [0x7F, 0x80, 0xFF, 0x100, 0x7FF, 0x800, 0xD7FF, 0xD800, 0xDBFF,
                  0xDC00, 0xDCFF, 0xDFFF, 0xE000, 0xFFFF, 0x10000, 0x10FFFF]
    pieces = PIECES + [b"", b"'\"\\\x00\n", b"ascii" * 32]
    for cp in boundaries:
        char = chr(cp).encode("utf-8", "surrogatepass")
        pieces.extend([char, char[:-1], char[:1] + b"x" + char[2:]])
    edges = pieces + [bytes([c]) for c in range(256)] + [bytes(range(256))]
    for r in edges:
        same("ascii-raw", outcome(rt.pys_ascii, bt(r)), ("ok", ascii_raw(r)), (r,))
    for _ in range(N):
        for r in [b"".join(R.choice(pieces) for _ in range(R.randrange(9))),
                  bytes(R.randrange(256) for _ in range(R.randrange(25)))]:
            same("ascii-raw", outcome(rt.pys_ascii, bt(r)), ("ok", ascii_raw(r)), (r,))


def fuzz_path():
    # os.path's string functions against posixpath's, which os.path is on POSIX: paths of
    # slashes, dots, names and "~", also of non-ASCII characters. abspath() and relpath() take
    # the working directory from CPython here, as they take runtime.c's when compiled
    rt.pys_getcwd = lambda: b(os.getcwd())
    parts = ["/", "/", ".", ".", "..", "a", "b.c", "é", "€", "𝄞", "~", " ", "//", "x.y.z", ".h"]

    def path():
        return "".join(R.choice(parts) for _ in range(R.randrange(9)))

    def strs(v):
        # a CPython result as runtime.py gives it: strs as Pystachy strs, a bool as an int
        return tuple(b(x) for x in v) if isinstance(v, tuple) else b(v) if isinstance(v, str) else int(v)

    def want(f, *a):
        r = outcome(f, *a)
        return (r[0], strs(r[1])) if r[0] == "ok" else r

    for _ in range(N):
        p, q = path(), path()
        for name in "basename dirname split splitext isabs normpath abspath".split():
            same("path." + name, outcome(getattr(rt, "pys_path_" + name), b(p)), want(getattr(posixpath, name), p), (p,))
        same("path.relpath", outcome(rt.pys_path_relpath, b(p), b(q)), want(posixpath.relpath, p, q), (p, q))
        same("path.join", outcome(rt.pys_path_join, b(p), b(q)), want(posixpath.join, p, q), (p, q))
        m = [path() for _ in range(R.randrange(4))] + [p + q for _ in range(R.randrange(2))]
        same("path.commonprefix", outcome(rt.pys_path_commonprefix, [b(x) for x in m]), want(posixpath.commonprefix, m), (m,))


def fuzz_int_text():
    # str(int) against CPython's, and int(str, base) against CPython's where its result fits in
    # 64 bits: past them runtime.py raises OverflowError, once the str is found to be an int.
    # The ASCII form of a str with other characters (pys_num_ascii: a space for each Unicode
    # space, a decimal digit's ASCII digit, and "?" for another character, where the text ends)
    # against CPython's _PyUnicode_TransformDecimalAndSpaceToASCII as unicodedata gives it, and
    # float()'s error (pys_float_badlit, which runtime.c's float() calls) against CPython's
    def num_ascii(s):
        out = ""
        for ch in s:
            d = unicodedata.decimal(ch, -1)
            out += ch if ord(ch) < 128 else " " if ch.isspace() else str(d) if d >= 0 else "?"
            if out[-1] == "?" and ch != "?":
                break
        return out

    def float_error(t):
        # CPython's ValueError for float(t), and the same text where t is a float
        r = ref(lambda: float(t))
        return r if r[0] != "ok" else ("ValueError", b("could not convert string to float: " + repr(t)))

    def want(s, base):
        r = outcome(int, u(s), base)
        if r[0] == "ok" and not fits(r):
            return ("OverflowError", "int() result does not fit in 64 bits")
        return (r[0], b(r[1])) if isinstance(r[1], str) else r

    def spell(v, base):
        n, out = abs(v), ""
        while n or not out:
            out = "0123456789abcdefghijklmnopqrstuvwxyz"[n % base] + out
            n //= base
        return ("-" if v < 0 else "") + out

    edge = [0, MAXI, MAXI - 1, -MAXI, -MAXI - 1, MAXI // 10, MAXI // 10 + 1]
    for k in range(64):
        edge += [10**k, 10**k - 1, 10**k + 1, -(10**k), 1 - 10**k, 1 << k, (1 << k) - 1, -(1 << k), -(1 << k) - 1]
    edge = [v for v in edge if -MAXI - 1 <= v <= MAXI]
    for v in edge + [R.randrange(-(10 ** R.randrange(1, 20)), 10 ** R.randrange(1, 20)) for _ in range(4 * N)]:
        if -MAXI - 1 <= v <= MAXI:
            same("str-int", outcome(rt.pys_str_int, v), ("ok", str(v)), (v,))
    # the values around the 64-bit limits in every base: where the last digit that fits is found
    for base in range(2, 37):
        pre = {2: "0b", 8: "0o", 16: "0x"}.get(base, "")
        for v in [MAXI, MAXI + 1, MAXI + 2, MAXI - 1, -MAXI - 1, -MAXI - 2, -MAXI, MAXI * base, MAXI * base + base - 1, (MAXI + 1) * base,
                  (MAXI + 1) // base, (MAXI + 1) // base * base, 0, 1, base - 1, base, 1 << 64, (1 << 64) - 1, -(1 << 64)]:
            d = spell(abs(v), base)
            forms = [spell(v, base), spell(v, base).upper(), "+" + d, " " + spell(v, base) + "\n", "00000" + d]
            if pre:
                forms += [pre + d, "-" + pre + d, pre.upper() + "_" + d, pre + "__" + d, pre, pre + "_"]
            for t in forms:
                for given in [base, 0, 10, 36]:
                    same("int-str", outcome(rt.pys_int_str, t, given), want(t, given), (t, given))
    # the syntax: signs, prefixes, single underscores, whitespace, a NUL, and other characters
    alphas = ["0123456789 _+-xXoObBaAfFzZ\t\n\x0b\x0c\r\x1c\x00.e", "0123456789_ ", "01_ -+xob",
              "0123456789 _+-\u0660\u0669\u00a0\u2003\u00e9\uff11\U0001d7ce\U0001d7d9"]
    for i in range(8 * N):
        t = b("".join(R.choice(alphas[i % 4]) for _ in range(R.randrange(9 if i % 3 else 24))))
        base = R.choice([10, 10, 10, 0, 0, 2, 8, 16, 36, 1, -1, 37, 3, 11, 35, R.randrange(-3, 40)])
        same("int-str", outcome(rt.pys_int_str, t, base), want(t, base), (t, base))
    # every decimal digit and space that is not ASCII, the digits of runs that follow another
    # (U+1D7CE on), digits that are not decimal (superscripts) and other characters
    wide = [chr(c) for c in range(128, 0x110000) if chr(c).isdecimal() or chr(c).isspace()]
    wide += ["\u00b2", "\u00bd", "\u2460", "\u00e9", "\u20ac", "\U0001d7cd", "\U00010000", "?", "'", '"', "\\"]
    for ch in wide:
        t = b("1" + ch + "2")
        same("num-ascii", wout(rt.pys_num_ascii, t), ("ok", b(num_ascii(u(t)))), (u(t),))
        same("int-str", outcome(rt.pys_int_str, t, 10), want(t, 10), (u(t), 10))
    for i in range(4 * N):
        t = "".join(R.choice(wide + list("0123456789 _+-.e")) for _ in range(R.randrange(12)))
        same("num-ascii", wout(rt.pys_num_ascii, b(t)), ("ok", b(num_ascii(t))), (t,))
        same("float-badlit", outcome(rt.pys_float_badlit, b(t)), float_error(t), (t,))
    for t in ["x" * 199, "x" * 200, "x" * 201, "\u00e9" * 300, "\u00e9" * 199 + "\u20ac", "x" * 198 + "\U0001d7ce", "\x00" * 300, "'\"" * 150]:
        for base in [0, 10, 16]:
            same("int-str", outcome(rt.pys_int_str, b(t), base), want(b(t), base), (t[:20], len(t), base))
        same("float-badlit", outcome(rt.pys_float_badlit, b(t)), float_error(t), (t[:20], len(t)))
    # CPython's limit of 4300 digits: it counts digits alone, in a base that is no power of two,
    # after the syntax is checked, but before a NUL ends the text
    z = "0" * 4300
    for t, base in [(z[1:] + "7", 10), (z + "7", 10), (z + "1", 16), ("0x" + z + "1", 0), ("0b" + z, 0), (z + "0", 32), ("-" + z[1:] + "_9", 10),
                    (" " + z[1:] + "1 ", 10), (z + "7", 3), (z + "7x", 10), (z + "7\x00", 10), (z + "7 \x00", 10), (z + "7 \x00 ", 10), (z + "_", 10),
                    ("1" * 4301, 10), ("1" * 4300, 10), ("1" * 4301, 2), ("0_" * 4301 + "0", 10), (z + "0", 0), (z + "1", 0), (z[1:] + "1", 0),
                    (z + "\u0660", 8), ("9" * 30, 10), ("-" + "9" * 30, 10), ("0" + "9" * 30, 0), ("x" * 300, 10), ("\u00e9" * 300, 10), ("'" * 300, 10),
                    ("12\x00", 10), ("12\x0034", 10), ("\x00", 10), ("", 10), ("_1", 10), ("1_", 10), ("1__2", 10), ("1_2", 10), ("0_7", 0), ("0_0", 0),
                    ("00", 0), ("0", 0), ("-0", 0), ("+0_0", 0), ("0x_f", 0), ("0x_f", 16), ("0_x_f", 16), ("0x", 16), ("0x", 36), ("0b2", 0), ("0b1", 36)]:
        same("int-str", outcome(rt.pys_int_str, b(t), base), want(b(t), base), (t[:30], len(t), base))


if ONLY in ("", "memory", "lists"):
    fuzz_lists()
    fuzz_list_search()
    fuzz_sorts()
    fuzz_str_memory()
    fuzz_fixed_strs()
    check_model()
if ONLY in ("", "ints"):
    fuzz_bigints()
if ONLY in ("", "memory", "sets"):
    fuzz_sets()
    fuzz_dyn_sets()
    fuzz_int_find_any()
    fuzz_dyn_arith()
    fuzz_dyn_iter()
    fuzz_dyn_bind()
if ONLY in ("", "memory", "dicts"):
    check_wide_dict_probes()
    fuzz_dicts()
if ONLY in ("", "memory", "walks"):
    fuzz_walks()
if ONLY in ("", "memory", "keys"):
    fuzz_keys()
if ONLY != "":
    print(f"{cases} cases, {fails} failed")
    sys.exit(1 if fails else 0)
fuzz_str()
fuzz_path()
fuzz_int_text()
fuzz_unicode_classification()
fuzz_unicode_case()
fuzz_replace()
fuzz_bytes()
fuzz_utf8_chunk()
fuzz_search()
fuzz_math()
fuzz_numeric()
fuzz_hash()
check_shifts()
fuzz_float_int()
fuzz_format()
fuzz_malformed()
fuzz_ascii()
print(f"{cases} cases, {fails} failed")
sys.exit(1 if fails else 0)
