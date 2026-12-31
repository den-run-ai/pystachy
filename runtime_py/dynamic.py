"""Dynamic values: a part of the runtime written in the subset, which runtime.py names.

Sections:
    dynamic values: ==, ordering, hashes and truth of Any's boxes
    dynamic values: len(), items, membership, slices and list methods
    dynamic values: iteration
    dynamic values: what drives an iterator
    dynamic values: int(), float(), floor/ceil/trunc, and a set's methods by an Any value

tools/split_runtime.py writes this docstring and the imports below it from its table of
sections; run it with --fix after adding a section or using a name of another part.
"""
import _rt

from runtime_py.numbers import pys_range_len
from runtime_py.text import pys_int_str, pys_str_contains
from runtime_py.lists import (
    pys_alloc, pys_alloc_atomic, pys_dyn_big, pys_list_append, pys_list_append_identity,
    pys_list_clear, pys_list_del, pys_list_del_slice, pys_list_extend, pys_list_get,
    pys_list_get_identity, pys_list_identity, pys_list_insert, pys_list_insert_identity,
    pys_list_new, pys_list_new_atomic, pys_list_pop, pys_list_pop_identity, pys_list_reverse,
    pys_list_set, pys_list_set_identity, pys_list_set_slice, pys_list_slice, pys_list_slice_step,
    pys_rt_not_in_list, pys_rt_oom, pys_rt_opt_in, pys_vtuple_slice, slice_count, slice_lo,
    slice_step,
)
from runtime_py.sets import (
    dict_key_big, dict_live, probe_next, pys_mpz_cmp, pys_mpz_hash, pys_rt_hash_long, pys_rt_sbig,
    pys_set_and, pys_set_and_list, pys_set_cmp, pys_set_copy, pys_set_ge_list, pys_set_has,
    pys_set_isdisjoint, pys_set_isdisjoint_list, pys_set_isub, pys_set_isub_list, pys_set_ixor,
    pys_set_ixor_dict, pys_set_ixor_list, pys_set_le_list, pys_set_new, pys_set_sub,
    pys_set_sub_dict, pys_set_update, pys_set_update_dict, pys_set_update_list, pys_set_xor,
    pys_set_xor_dict, pys_set_xor_list, set_add, set_discard, set_hash, set_shrink,
)
from runtime_py.dicts import (
    dict_entry, dict_mask, dict_step, int_key_hash, pys_dict_big_find, pys_dict_del,
    pys_dict_getitem, pys_dict_has, pys_dict_next, pys_dict_prev, pys_dict_set, pys_dict_update,
    pys_rt_dbuild, pys_rt_dclean, pys_rt_dfind, pys_rt_dretable, pys_rt_dset, pys_rt_keysize,
    pys_rt_probe,
)
from runtime_py.descriptors import (
    cmpop, desc_of, eqv, opv, pys_hash_id, pys_obj_cmp, pys_obj_eq, pys_repr, pys_rt_hash_float,
    pys_rt_hfset, pys_rt_htuple, pys_rt_str_hash, pys_str, vtuple_items,
)
from runtime_py.arithmetic import (
    pys_big_cmp, pys_big_cmp_float, pys_big_float, pys_big_from_float, pys_big_from_str, pys_ceil,
    pys_f2i, pys_floor, pys_m_trunc,
)
from runtime_py.strs import (
    pys_str_eq, pys_text_at, pys_text_get, pys_text_len, pys_text_next, pys_text_prev,
    pys_text_slice, pys_text_slice_step, str_bytes,
)


# ---------- dynamic values: ==, ordering, hashes and truth of Any's boxes ----------
# A box (runtime.c's Dyn) holds its type's DynType and a payload word. A DynType's kind (DK_*): 0
# None, 1 bool, 2 int, 3 float, 4 str, 5 list, 6 dict, 7 tuple, 8 an object, 9 a function, 10 a
# builtin iterator, 11 a generator, 12 a type. Its flags (DF_*): 1, 2, 4 and 16 the class's ==,
# ordering, hash and != run the program's helpers; 32 its comparison methods take a value of any
# type (dobj); 64 a compiler-owned iterator class; 128 an int past 64 bits, whose payload is its
# Mpz. runtime.c keeps the boxes, their DynTypes and the tests of a box's type (pys_dyn_isa,
# pys_dyn_role_isa), whose payload guards tools/lean_boundary checks; docs/dynamic-any.md gives
# what these comparisons support.


def pys_dyn_role_isa(x: _rt.Ptr, t: _rt.Ptr) -> int: ...
def pys_rt_dyntype_bigint() -> _rt.Ptr: ...
def pys_rt_dyntype_int() -> _rt.Ptr: ...
def pys_rt_dyntype_bool() -> _rt.Ptr: ...


@_rt.inline
@_rt.unchecked
def dtype(x: _rt.Ptr) -> _rt.Ptr:
    return _rt.getp(x, "Dyn.t")


@_rt.inline
@_rt.unchecked
def dkind(x: _rt.Ptr) -> int:
    return _rt.get(_rt.getp(x, "Dyn.t"), "DynType.kind")


@_rt.inline
@_rt.unchecked
def dval(x: _rt.Ptr) -> int:
    return _rt.get(x, "Dyn.v")


@_rt.inline
@_rt.unchecked
def dset(x: _rt.Ptr) -> bool:
    # a set or a frozenset, whose payload is its Set
    k = dkind(x)
    return k == 13 or k == 14


@_rt.inline
@_rt.unchecked
def dnum(x: _rt.Ptr) -> bool:
    # an int or a bool
    k = dkind(x)
    return k == 2 or k == 1


@_rt.inline
@_rt.unchecked
def dwide(x: _rt.Ptr) -> bool:
    # an int past 64 bits (pys_dyntype_bigint's box), whose payload is its Mpz
    return _rt.addr(_rt.getp(x, "Dyn.t")) == _rt.addr(pys_rt_dyntype_bigint())


@_rt.inline
@_rt.unchecked
def dlo(x: _rt.Ptr) -> int:
    # a number's 64-bit part as a promoting int's two words give it (0 past 64 bits), and dhi its Mpz
    return 0 if dwide(x) else dval(x)


@_rt.inline
@_rt.unchecked
def dhi(x: _rt.Ptr) -> _rt.Ptr:
    return _rt.ptr(dval(x)) if dwide(x) else _rt.nil()


@_rt.inline
@_rt.unchecked
def dyn_ops(o: _rt.Ptr) -> _rt.Ptr:
    # the DynOps of box o's class (its DynType's protocol callbacks), or null where it has none
    return _rt.getp(dtype(o), "DynType.ops")


@_rt.inline
@_rt.unchecked
def dyn_iter_hook(o: _rt.Ptr) -> _rt.Ptr:
    # the compiled __iter__ of box o's class (its DynOps'), or null: one place that reads it
    ops = dyn_ops(o)
    return _rt.nil() if _rt.null(ops) else _rt.getp(ops, "DynOps.iter")


@_rt.inline
@_rt.unchecked
def dyn_next_hook(o: _rt.Ptr) -> _rt.Ptr:
    # the compiled __next__ of box o's class, or null
    ops = dyn_ops(o)
    return _rt.nil() if _rt.null(ops) else _rt.getp(ops, "DynOps.next")


@_rt.inline
@_rt.unchecked
def dyn_len_hook(o: _rt.Ptr) -> _rt.Ptr:
    # the compiled __len__ of box o's class, or null
    ops = dyn_ops(o)
    return _rt.nil() if _rt.null(ops) else _rt.getp(ops, "DynOps.len")


@_rt.unchecked
def dname(x: _rt.Ptr) -> str:
    # the name of box x's type, for an error's text
    return _rt.as_str(_rt.getp(_rt.getp(x, "Dyn.t"), "DynType.name"))


@_rt.unchecked
def same_name(a: _rt.Ptr, b: _rt.Ptr) -> bool:
    return pys_str_eq(_rt.as_str(_rt.getp(a, "DynType.name")), _rt.as_str(_rt.getp(b, "DynType.name"))) != 0


@_rt.unchecked
def pys_dyn_same_type(a: _rt.Ptr, b: _rt.Ptr) -> int:
    # type(x) is type(y) of the boxes of DynTypes a and b (null where no box holds a value of that
    # type). Generators, functions and builtin iterators can have distinct storage descriptors for
    # one Python type. Only compiler-owned builtin iterator classes carry DF_ITER: a user class
    # with the same name remains distinct. This does not make their payloads interchangeable
    if _rt.addr(a) == _rt.addr(b):
        return 1
    if _rt.null(a) or _rt.null(b):
        return 0
    ka = _rt.get(a, "DynType.kind")
    kb = _rt.get(b, "DynType.kind")
    if ka == kb and (ka == 2 or ka == 5 or ka == 11):
        return 1
    if ka == 9 and kb == 9:
        return 1 if same_name(a, b) else 0
    ai = ka == 10 or (ka == 8 and _rt.get(a, "DynType.flags") & 64 != 0)
    bi = kb == 10 or (kb == 8 and _rt.get(b, "DynType.flags") & 64 != 0)
    return 1 if ai and bi and same_name(a, b) else 0


@_rt.unchecked
def pys_dyn_truth(x: _rt.Ptr) -> int:
    # bool(x): an object of a class without __bool__ and __len__ is true (the program tests those
    # first)
    k = dkind(x)
    if k == 0:
        return 0
    if k == 1 or k == 2:
        return 1 if dval(x) != 0 else 0
    if k == 3:
        return 1 if _rt.bits_float(dval(x)) != 0.0 else 0
    if k == 4:
        return 1 if _rt.get(_rt.ptr(dval(x)), "Str.len") != 0 else 0
    if k == 5:
        return 1 if _rt.get(_rt.ptr(dval(x)), "List.len") != 0 else 0
    if k == 6:
        return 1 if _rt.get(_rt.ptr(dval(x)), "Dict.len") != 0 else 0
    if k == 7:
        return 1 if _rt.get(_rt.ptr(dval(x)), "VTuple.len") != 0 else 0
    if k == 13 or k == 14:
        return 1 if _rt.get(_rt.ptr(dval(x)), "Set.len") != 0 else 0
    return 1


# ==, ordering and hash, also of a box in a container (descriptor A). Objects of one class, or of a
# class and its subclass, compare as typed code compares them, through the program's helpers of the
# class both are objects of (dhier); an object and another value, an object of an unrelated class
# among them, as CPython's do_richcompare: the left operand's method, else the right one's reflected
# method (dobj), else identity for == and != and TypeError for an ordering. There is no
# NotImplemented (#499): the first method that runs gives the result. An unavailable compiled body
# raises explicitly, rather than silently replacing the method with identity.


@_rt.unchecked
def dhier(a: _rt.Ptr, b: _rt.Ptr) -> _rt.Ptr:
    if dkind(a) != 8 or dkind(b) != 8:
        return _rt.nil()
    if pys_dyn_role_isa(b, dtype(a)) != 0:
        return dtype(a)
    if pys_dyn_role_isa(a, dtype(b)) != 0:
        return dtype(b)
    return _rt.nil()


@_rt.cold
@_rt.noinline
@_rt.unchecked
def dobj_uncompiled(a: _rt.Ptr, b: _rt.Ptr, k: int) -> None:
    m = "__eq__" if k == 0 else "__ne__" if k == 1 else "__lt__" if k == 2 else "__le__" if k == 3 else "__gt__" if k == 4 else "__ge__"
    raise TypeError("unsupported dynamic comparison: " + dname(a) + "." + m + " could not be compiled for " + dname(b))


@_rt.unchecked
def dobj(a: _rt.Ptr, b: _rt.Ptr, k: int) -> int:
    # comparison k (0 ==, 1 !=, 2 <, 3 <=, 4 >, 5 >=) of the object a with b by a's class's own
    # method, which the program's helper calls with b as an Any value (pys_obj_cmp(-1 - id, 1 + k,
    # a, b)): 0 or 1, its result, 2 where a is no object or its class has no such method, as
    # object's methods decline, or 3 where its method's body cannot compile for b. Only absence may
    # try the reflected method; an unavailable body is not Python's NotImplemented and must never
    # become a boolean result
    if dkind(a) != 8 or _rt.get(dtype(a), "DynType.flags") & 32 == 0:
        return 2
    r = pys_obj_cmp(-1 - _rt.get(dtype(a), "DynType.cls"), 1 + k, dval(a), _rt.addr(b))
    if r == 3:
        dobj_uncompiled(a, b, k)
    return r


@_rt.unchecked
def dyn_list_compare(a: _rt.Ptr, b: _rt.Ptr, op: int) -> int:
    # Lists of different descriptors (op -1 ==, 0..3 an ordering) still denote the same Python type.
    # Compare each payload through its own item reader; decoding both with the left descriptor
    # would reinterpret integers as pointers (or pointers as integers). Keep the ordinary
    # same-layout paths in eqv/opv, including their existing treatment of nested dynamic graphs. A
    # callback may change either list, so lengths, and the ordering pair after equality, are read
    # again
    x = _rt.ptr(dval(a))
    y = _rt.ptr(dval(b))
    i = 0
    if op < 0 and _rt.get(x, "List.len") != _rt.get(y, "List.len"):
        return 0
    while i < _rt.get(x, "List.len") and i < _rt.get(y, "List.len"):
        if pys_rt_dyn_eqitem(pys_rt_dyn_list_at(a, i), pys_rt_dyn_list_at(b, i)) == 0:
            break
        i += 1
    if i >= _rt.get(x, "List.len") or i >= _rt.get(y, "List.len"):
        xn = _rt.get(x, "List.len")
        yn = _rt.get(y, "List.len")
        if op < 0:
            return 1 if xn == yn else 0
        return 1 if cmpop((1 if xn > yn else 0) - (1 if xn < yn else 0), op) else 0
    if op < 0:
        return 0
    return pys_dyn_cmp(pys_rt_dyn_list_at(a, i), pys_rt_dyn_list_at(b, i), op)


@_rt.unchecked
def pys_dyn_eq(a: _rt.Ptr, b: _rt.Ptr) -> int:
    ka = dkind(a)
    kb = dkind(b)
    if ka == 8 or kb == 8:
        t = dhier(a, b)
        if not _rt.null(t):
            # (x == x runs __eq__ too; a container's search tries identity first)
            if _rt.get(t, "DynType.flags") & 1 != 0:
                return pys_obj_eq(_rt.get(t, "DynType.cls"), dval(a), dval(b))
            return 1 if dval(a) == dval(b) else 0
        r = dobj(a, b, 0)
        if r == 2:
            r = dobj(b, a, 0)
        return 0 if r >= 2 else r  # (no method that runs: identity, and these are not one object)
    if dnum(a) and dnum(b):
        if not dwide(a) and not dwide(b):
            return 1 if dval(a) == dval(b) else 0
        return 1 if pys_big_cmp(dlo(a), dhi(a), dlo(b), dhi(b)) == 0 else 0
    if ka == 3 or kb == 3:
        if ka == 3 and kb == 3:
            return 1 if _rt.bits_float(dval(a)) == _rt.bits_float(dval(b)) else 0
        if ka == 3 and dnum(b):
            return 1 if pys_big_cmp_float(dlo(b), dhi(b), _rt.bits_float(dval(a))) == 0 else 0
        if kb == 3 and dnum(a):
            return 1 if pys_big_cmp_float(dlo(a), dhi(a), _rt.bits_float(dval(b))) == 0 else 0
        return 0
    if dset(a) and dset(b):
        return 1 if pys_set_cmp(_rt.ptr(dval(a)), _rt.ptr(dval(b)), 4) != 0 else 0  # (a set equals a frozenset of its elements)
    if ka != kb:
        return 0
    if ka == 0:
        return 1
    if ka == 9:
        # (the same function, and object or env)
        return 1 if _rt.addr(dtype(a)) == _rt.addr(dtype(b)) and dval(a) == dval(b) else 0
    if ka == 5 and _rt.addr(dtype(a)) != _rt.addr(dtype(b)):
        return dyn_list_compare(a, b, -1)
    return 1 if eqv(dval(a), dval(b), desc_of(_rt.getp(dtype(a), "DynType.desc"))) else 0


@_rt.unchecked
def pys_dyn_ne(a: _rt.Ptr, b: _rt.Ptr) -> int:
    # a != b: where the class both objects are of (as for ==) or a subclass defines __ne__ (DF_NE),
    # the program's helper, pys_obj_cmp(-1 - id, 0, a, b), runs it as typed code does; else not ==,
    # as object.__ne__ inverts __eq__. An object and another value: as for ==, by __ne__
    if dkind(a) == 8 or dkind(b) == 8:
        t = dhier(a, b)
        if not _rt.null(t):
            if _rt.get(t, "DynType.flags") & 16 != 0:
                return 1 if pys_obj_cmp(-1 - _rt.get(t, "DynType.cls"), 0, dval(a), dval(b)) != 0 else 0
            return 0 if pys_dyn_eq(a, b) != 0 else 1
        r = dobj(a, b, 1)  # (a's __ne__, else not its __eq__, as object.__ne__ inverts it)
        if r == 2:
            r = dobj(b, a, 1)
        return 1 if r >= 2 else r
    return 0 if pys_dyn_eq(a, b) != 0 else 1


@_rt.unchecked
def pys_rt_dyn_eqitem(a: _rt.Ptr, b: _rt.Ptr) -> int:
    # the items of a container: identity first, as CPython's PyObject_RichCompareBool (a float box is
    # a float object here, so a NaN equals itself in a list)
    if _rt.addr(a) == _rt.addr(b):
        return 1
    if dkind(a) != 3 and _rt.addr(dtype(a)) == _rt.addr(dtype(b)) and dval(a) == dval(b):
        return 1
    return 1 if pys_dyn_eq(a, b) != 0 else 0


@_rt.unchecked
def dyn_keyeq(a: _rt.Ptr, b: _rt.Ptr) -> int:
    # two keys of an Any-keyed dict whose comparison runs no code (the probes', #780): 1 or 0 for
    # boxes of one type that compares by payload, a str by its bytes and an int or a bool by its
    # value; else 2, for dkeyeq to compare as pys_rt_dyn_eqitem does (1, 1.0 and True are one key;
    # a NaN; objects)
    if _rt.addr(dtype(a)) != _rt.addr(dtype(b)):
        return 2
    k = dkind(a)
    if dwide(a):
        return 1 if pys_mpz_cmp(_rt.ptr(dval(a)), _rt.ptr(dval(b))) == 0 else 0
    if k == 4:
        if dval(a) == dval(b):
            return 1
        return 1 if pys_str_eq(_rt.as_str(_rt.ptr(dval(a))), _rt.as_str(_rt.ptr(dval(b)))) != 0 else 0
    if k == 2 or k == 1:
        return 1 if dval(a) == dval(b) else 0
    return 2


@_rt.cold
@_rt.noinline
@_rt.unchecked
def dyn_noorder(a: _rt.Ptr, b: _rt.Ptr, op: int) -> None:
    raise TypeError("'" + ("<" if op == 0 else "<=" if op == 1 else ">" if op == 2 else ">=")
                    + "' not supported between instances of '" + dname(a) + "' and '" + dname(b) + "'")


@_rt.unchecked
def pys_dyn_cmp(a: _rt.Ptr, b: _rt.Ptr, op: int) -> int:
    # a OP b, op 0..3: < <= > >=
    ka = dkind(a)
    kb = dkind(b)
    if ka == 8 or kb == 8:
        t = dhier(a, b)
        if not _rt.null(t) and _rt.get(t, "DynType.flags") & 2 != 0:
            return 1 if pys_obj_cmp(_rt.get(t, "DynType.cls"), op, dval(a), dval(b)) != 0 else 0
        if _rt.null(t):
            r = dobj(a, b, 2 + op)
            if r == 2:
                r = dobj(b, a, 2 + (op ^ 2))  # (the reflected method: < and >, <= and >= swap)
            if r < 2:
                return r
        dyn_noorder(a, b, op)
        return 0  # (not reached)
    if dnum(a) and dnum(b):
        if not dwide(a) and not dwide(b):
            return 1 if cmpop((1 if dval(a) > dval(b) else 0) - (1 if dval(a) < dval(b) else 0), op) else 0
        return 1 if cmpop(pys_big_cmp(dlo(a), dhi(a), dlo(b), dhi(b)), op) else 0
    if (ka == 3 or dnum(a)) and (kb == 3 or dnum(b)):
        if ka == 3 and kb == 3:
            return 1 if opv(dval(a), dval(b), str_bytes("f"), op) else 0
        c = 0
        if ka == 3:
            c = -pys_big_cmp_float(dlo(b), dhi(b), _rt.bits_float(dval(a)))
        else:
            c = pys_big_cmp_float(dlo(a), dhi(a), _rt.bits_float(dval(b)))
        return 0 if c == 2 or c == -2 else 1 if cmpop(c, op) else 0  # (a NaN: unordered, every comparison false)
    if dset(a) and dset(b):
        return 1 if pys_set_cmp(_rt.ptr(dval(a)), _rt.ptr(dval(b)), op) != 0 else 0  # (subsets and supersets, of either kind)
    if ka != kb or (ka != 4 and ka != 5 and ka != 7):
        dyn_noorder(a, b, op)
    if ka == 5 and _rt.addr(dtype(a)) != _rt.addr(dtype(b)):
        return dyn_list_compare(a, b, op)
    return 1 if opv(dval(a), dval(b), desc_of(_rt.getp(dtype(a), "DynType.desc")), op) else 0


@_rt.unchecked
def pys_rt_hdyn(x: _rt.Ptr) -> int:
    # an Any key's hash (hkey's): a str's cached one in one call, else pys_dyn_hash's, which is the same
    if dkind(x) == 4:
        return pys_rt_str_hash(_rt.ptr(dval(x)))
    return pys_dyn_hash(x)


@_rt.cold
@_rt.noinline
@_rt.unchecked
def dyn_unhashable(x: _rt.Ptr) -> None:
    raise TypeError("unhashable type: '" + dname(x) + "'")


@_rt.unchecked
def pys_dyn_hash(x: _rt.Ptr) -> int:
    k = dkind(x)
    if k == 0:
        return 4238894112  # (hash(None) since CPython 3.12)
    if k == 1 or k == 2:
        return pys_mpz_hash(_rt.ptr(dval(x))) if dwide(x) else pys_rt_hash_long(dval(x))
    if k == 3:
        return pys_rt_hash_float(_rt.bits_float(dval(x)))
    if k == 4:
        return pys_rt_str_hash(_rt.ptr(dval(x)))
    if k == 7:
        t = _rt.ptr(dval(x))
        return pys_rt_htuple(vtuple_items(t), _rt.get(t, "VTuple.len"), str_bytes("A"), 0)
    if k == 8:
        if _rt.get(dtype(x), "DynType.flags") & 4 != 0:
            return pys_obj_eq(-1 - _rt.get(dtype(x), "DynType.cls"), dval(x), 0)
        return pys_hash_id(_rt.ptr(dval(x)))
    if k == 9 or k == 10 or k == 11 or k == 12:
        return pys_hash_id(_rt.ptr(dval(x)))
    if k == 14:
        return pys_rt_hfset(_rt.ptr(dval(x)))  # (of its elements' hashes, which its table keeps; a set is unhashable)
    dyn_unhashable(x)
    return 0  # (not reached)


@_rt.noinline
@_rt.unchecked
def pys_dict_find_int_nobox(d: _rt.Ptr, value: int) -> int:
    # A typed integer query in a canonical Any dictionary, without materializing its box. Return
    # the entry, -1 for absence, or -2 before a comparison that needs the original query object.
    # The caller boxes its original value on that last path and repeats the ordinary lookup. All
    # comparisons before the fallback were pure, so this preserves callback order, identity and
    # mutation restarts. Hashes and probe order stay unchanged; this helper neither allocates nor
    # mutates the dictionary
    if _rt.get(d, "Dict.size") == 0:
        return -1
    h = pys_rt_hash_long(value)
    m = _rt.get(d, "Dict.size") - 1
    i = h & m
    p = h
    while True:
        pys_rt_probe()
        e = _rt.i32_at(_rt.getp(d, "Dict.idx"), i)
        if e == 0:
            return -1
        if e > 0 and _rt.word(_rt.getp(d, "Dict.hs"), e - 1) == h:
            key = _rt.ptr(_rt.word(_rt.getp(d, "Dict.keys"), e - 1))
            t = _rt.addr(dtype(key))
            if t != _rt.addr(pys_rt_dyntype_int()) and t != _rt.addr(pys_rt_dyntype_bool()):
                return -2
            if dval(key) == value:
                return e - 1
        p = _rt.lshr(p, 5)
        i = dict_step(i, p, m)
    return -1  # (not reached)


# An Any query of a dict of int keys or a set of ints (Gen.gen_int_key_entry's), which need not be
# an int: the entry of the key equal to it, or the set's slot, else -1. The query is hashed once,
# even where the table is empty, as CPython hashes a key before it looks (its __hash__ runs). An
# __eq__ that changes the table, or the entry or slot it compared, starts the lookup again, as
# CPython's lookdict and set_lookkey do; a set's table of 8 slots is CPython's smalltable, which
# stays the same table when it is rebuilt at that size (set_elem_eq's).


@_rt.unchecked
def int_query_eq(lo: int, m: _rt.Ptr, q: _rt.Ptr) -> int:
    # Is the int key lo (m: its Mpz past 64 bits, whose slot holds a sentinel) equal to q, as
    # pys_dyn_eq says of the key's box and q? A number is compared as it is, which boxes nothing;
    # an object's __eq__ may keep its argument, so it gets a box of the key on the heap
    k = dkind(q)
    if k == 8:
        return pys_dyn_eq(pys_dyn_big(lo, m), q)
    a = lo if _rt.null(m) else 0
    if k == 1 or k == 2:
        return 1 if pys_big_cmp(a, m, dlo(q), dhi(q)) == 0 else 0
    if k == 3:
        return 1 if pys_big_cmp_float(a, m, _rt.bits_float(dval(q))) == 0 else 0
    return 0  # (no other kind of value equals an int)


@_rt.unchecked
def dict_native_int_next(d: _rt.Ptr, h: int, last: int) -> int:
    # the first entry after entry last of d, a dict of native int keys, whose key's CPython hash
    # is h, or -1. A 64-bit int x of hash h is one of a few: |x| is |h| plus a multiple of
    # 2**61 - 1, of h's sign (either sign for 0, and -1's too for -2), each looked up as itself;
    # a key past 64 bits is stored under int_key_hash(h), as pys_rt_hbig places it (#2060)
    b = -1
    if h <= -2305843009213693951 or h >= 2305843009213693951:
        return -1  # (no int has such a hash)
    s = 0
    while s < 3:
        x = h if s < 2 else -1
        if (s == 0 and h >= 0) or (s == 1 and h <= 0) or (s == 2 and h == -2):
            while True:
                if pys_rt_hash_long(x) == h:
                    e = dict_entry(d, x)
                    if e > last and (b < 0 or e < b):
                        b = e
                if s == 0:
                    if x > 9223372036854775807 - 2305843009213693951:
                        break
                    x += 2305843009213693951
                else:
                    if x < -9223372036854775807 - 1 + 2305843009213693951:
                        break
                    x -= 2305843009213693951
        s += 1
    if _rt.get(d, "Dict.size") != 0 and not _rt.null(_rt.getp(d, "Dict.kb")) and pys_rt_opt_in() != 0:
        hk = int_key_hash(h)
        m = dict_mask(d)
        i = hk & m
        p = hk
        while True:
            pys_rt_probe()
            e = _rt.i32_at(_rt.getp(d, "Dict.idx"), i)
            if e == 0:
                break
            if e > 0 and _rt.word(_rt.getp(d, "Dict.hs"), e - 1) == hk and not _rt.null(dict_key_big(d, e - 1)):
                if e - 1 > last and (b < 0 or e - 1 < b):
                    b = e - 1
            p = _rt.lshr(p, 5)
            i = dict_step(i, p, m)
    return b


@_rt.unchecked
def dict_native_int_find_any(d: _rt.Ptr, q: _rt.Ptr, h: int) -> int:
    # pys_dict_int_find_any has handled wide ints. For native keys hashed by int_key_hash,
    # look up a 64-bit int or a float that equals one as that int. Compare any other
    # possible match with the keys whose CPython hash is h, in entry order. An __eq__ that changes
    # the table, or the key it compared, starts again (#2060). (lookdict's probes follow its slots,
    # which may compare a key again or a later key first: a hole here keeps no key)
    k = dkind(q)
    if k == 1 or k == 2:
        return dict_entry(d, dval(q))
    elif k == 3:
        f = _rt.bits_float(dval(q))
        if f >= -9223372036854775808.0 and f < 9223372036854775808.0:
            return dict_entry(d, _rt.f2i(f)) if _rt.ftrunc(f) == f else -1
    elif k != 8:
        return -1  # (no other kind of value equals an int)
    last = -1
    while True:
        e = dict_native_int_next(d, h, last)
        if e < 0:
            return -1
        keys = _rt.getp(d, "Dict.keys")
        x = _rt.word(keys, e)
        xm = dict_key_big(d, e)
        eq = int_query_eq(x, xm, q)
        if e >= _rt.get(d, "Dict.n") or _rt.addr(_rt.getp(d, "Dict.keys")) != _rt.addr(keys) or not dict_live(d, e) or _rt.word(keys, e) != x or _rt.addr(dict_key_big(d, e)) != _rt.addr(xm):
            last = -1  # (cleared, shrunk, rebuilt or replaced: entry e may be stale, past Dict.n)
        elif eq != 0:
            return e
        else:
            last = e


@_rt.noinline
@_rt.unchecked
def pys_dict_int_find_any(d: _rt.Ptr, q: _rt.Ptr) -> int:
    # An exact wide int needs no callbacks. Probe once with the table's hash scheme
    # instead of rescanning all colliding wide keys for each candidate.
    if dwide(q):
        return pys_dict_big_find(d, 0, _rt.ptr(dval(q)))
    h = pys_rt_hdyn(q)
    if _rt.get(d, "Dict.kind") & 2 == 0:
        return dict_native_int_find_any(d, q, h)
    while True:
        if _rt.get(d, "Dict.size") == 0:
            return -1
        m = dict_mask(d)
        i = h & m
        p = h
        again = False
        while not again:
            pys_rt_probe()
            idx = _rt.getp(d, "Dict.idx")
            e = _rt.i32_at(idx, i)
            if e == 0:
                return -1
            if e > 0 and _rt.word(_rt.getp(d, "Dict.hs"), e - 1) == h:
                x = _rt.word(_rt.getp(d, "Dict.keys"), e - 1)
                xm = dict_key_big(d, e - 1)
                eq = int_query_eq(x, xm, q)
                if _rt.addr(_rt.getp(d, "Dict.idx")) != _rt.addr(idx) or _rt.i32_at(_rt.getp(d, "Dict.idx"), i) != e:
                    again = True
                elif _rt.word(_rt.getp(d, "Dict.keys"), e - 1) != x or _rt.addr(dict_key_big(d, e - 1)) != _rt.addr(xm):
                    again = True
                elif eq != 0:
                    return e - 1
            if not again:
                p = _rt.lshr(p, 5)
                i = dict_step(i, p, m)
    return -1  # (not reached)


@_rt.noinline
@_rt.unchecked
def pys_set_int_find_any(s: _rt.Ptr, q: _rt.Ptr) -> int:
    if dkind(q) == 13:
        return -1  # (a set, which CPython looks up as the frozenset of its elements: no int)
    h = pys_rt_hdyn(q)
    while True:
        mask = _rt.get(s, "Set.mask")
        i = h & mask
        p = h
        again = False
        while not again:
            probes = 9 if i + 9 <= mask else 0
            j = i
            while True:
                pys_rt_probe()
                hj = _rt.word(_rt.getp(s, "Set.hs"), j)
                if hj == h:
                    keys = _rt.getp(s, "Set.keys")
                    x = _rt.word(keys, j)
                    xm = pys_rt_sbig(s, j)
                    eq = int_query_eq(x, xm, q)
                    if _rt.addr(_rt.getp(s, "Set.keys")) != _rt.addr(keys) and (mask != 7 or _rt.get(s, "Set.mask") != 7):
                        again = True
                    elif _rt.word(_rt.getp(s, "Set.hs"), j) != h or _rt.word(_rt.getp(s, "Set.keys"), j) != x:
                        again = True
                    elif _rt.addr(pys_rt_sbig(s, j)) != _rt.addr(xm):
                        again = True
                    elif eq != 0:
                        return j
                    if again:
                        break
                elif hj == -1 and _rt.word(_rt.getp(s, "Set.keys"), j) == 0:
                    return -1
                if probes == 0:
                    break
                probes -= 1
                j += 1
            if not again:
                p = _rt.lshr(p, 5)
                i = probe_next(i, p, mask)
    return -1  # (not reached)


# ---------- dynamic values: len(), items, membership, slices and list methods ----------
# A list box's list holds boxes, but a native list[int]'s box (pys_dyntype_intlist's or
# pys_dyntype_biglist's, in a program that opts in to one) holds int slots, with each item's box
# in the list's identity companion: dnative tells them apart, and every read and store of an
# item below goes through pys_rt_dyn_list_at and pys_rt_dyn_list_store, which keep the two in
# step. A Python list tag is not a proof that its slots hold boxes.


def pys_dyn_int(v: int) -> _rt.Ptr: ...
def pys_dyn_ref(t: _rt.Ptr, p: _rt.Ptr) -> _rt.Ptr: ...
def pys_rt_dyntype_str() -> _rt.Ptr: ...
def pys_rt_dyntype_list() -> _rt.Ptr: ...
def pys_rt_dyntype_tuple() -> _rt.Ptr: ...
def pys_rt_dyntype_intlist() -> _rt.Ptr: ...
def pys_rt_dyn_none() -> _rt.Ptr: ...
def pys_rt_dyn_native(o: _rt.Ptr) -> int: ...
def pys_fail(m: _rt.Ptr) -> None: ...
def pys_rt_dyn_type_error(m: int, s: str, x: _rt.Ptr) -> None: ...


@_rt.inline
@_rt.unchecked
def dnative(o: _rt.Ptr) -> bool:
    return pys_rt_dyn_native(o) != 0


@_rt.inline
@_rt.unchecked
def dlist(o: _rt.Ptr) -> _rt.Ptr:
    # the list, dict, tuple, str or Set of a box of one
    return _rt.ptr(dval(o))


@_rt.unchecked
def dyn_iterable(o: _rt.Ptr) -> bool:
    # a builtin container (a set and a frozenset too), a str, a builtin iterator or an object whose
    # class defines __iter__
    k = dkind(o)
    return (k >= 4 and k <= 7) or k == 10 or k == 13 or k == 14 or not _rt.null(dyn_iter_hook(o))


@_rt.unchecked
def pys_rt_dyn_list_at(o: _rt.Ptr, i: int) -> _rt.Ptr:
    # o[i] of list box o (IndexError past its ends): a native list gives the original int's box
    if dnative(o):
        return pys_list_get_identity(dlist(o), i, 1)
    return _rt.ptr(pys_list_get(dlist(o), i))


@_rt.unchecked
def dyn_list_slot(o: _rt.Ptr, v: _rt.Ptr) -> int:
    # box v's slot in native list box o: an int's value, or -2**63 for one past 64 bits, which only a
    # promoting list (pys_dyntype_biglist's) holds
    if dkind(v) != 2:
        raise TypeError("native list[int] requires int, got " + dname(v))
    if dwide(v) and _rt.addr(dtype(o)) == _rt.addr(pys_rt_dyntype_intlist()):
        raise OverflowError("Python int too large to convert to C long")
    return -9223372036854775807 - 1 if dwide(v) else dval(v)


@_rt.unchecked
def pys_rt_dyn_list_store(o: _rt.Ptr, i: int, v: _rt.Ptr, method: int) -> None:
    # list box o's append of v (method 0), insert of v at i (1) or o[i] = v (2)
    l = dlist(o)
    if method == 2:
        n = _rt.get(l, "List.len")
        if i < 0:
            i += n
        if i < 0 or i >= n:
            raise IndexError("list assignment index out of range")
    if dnative(o):
        slot = dyn_list_slot(o, v)
        if method == 0:
            pys_list_append_identity(l, slot, v, 1)
        elif method == 1:
            pys_list_insert_identity(l, i, slot, v, 1)
        else:
            pys_list_set_identity(l, i, slot, v, 1)
    elif method == 0:
        pys_list_append(l, _rt.addr(v))
    elif method == 1:
        pys_list_insert(l, i, _rt.addr(v))
    else:
        pys_list_set(l, i, _rt.addr(v))


@_rt.unchecked
def pys_rt_dyn_list_boxed_slice(o: _rt.Ptr, lo: int, hi: int, st: int) -> _rt.Ptr:
    # o[lo:hi:st] of list box o, a new list of boxes: it takes its items' identities, never a native
    # source's restriction of what it may store (copy()'s path too)
    l = dlist(o)
    if not dnative(o):
        return pys_list_slice(l, lo, hi) if st == 1 else pys_list_slice_step(l, lo, hi, st)
    st = slice_step(st)
    lo = slice_lo(lo, st, _rt.get(l, "List.len"))
    n = slice_count(lo, hi, st, _rt.get(l, "List.len"))
    pys_list_identity(l, 1)
    r = pys_list_new(n)
    for i in range(n):
        _rt.put(_rt.getp(r, "List.a"), i, _rt.word(_rt.getp(l, "List.ids"), lo + i * st + 1))
    _rt.set(r, "List.len", n)
    return r


@_rt.unchecked
def pys_dyn_len(x: _rt.Ptr) -> int:
    k = dkind(x)
    if k == 4:
        return pys_text_len(_rt.as_str(dlist(x)))
    if k == 5:
        return _rt.get(dlist(x), "List.len")
    if k == 6:
        return _rt.get(dlist(x), "Dict.len")
    if k == 7:
        return _rt.get(dlist(x), "VTuple.len")
    if k == 13 or k == 14:
        return _rt.get(dlist(x), "Set.len")
    pys_rt_dyn_type_error(0, "", x)  # (formatted without allocating: RUNTIME gives len() no A)
    return -1  # (not reached)


@_rt.cold
@_rt.noinline
@_rt.unchecked
def dyn_index_error(o: _rt.Ptr, k: _rt.Ptr) -> None:
    # k, which is not an int or a bool of 64 bits, as sequence o's index
    if dnum(k):
        raise IndexError("cannot fit 'int' into an index-sized integer")
    if dkind(o) == 4:
        raise TypeError("string indices must be integers, not '" + dname(k) + "'")
    raise TypeError(dname(o) + " indices must be integers or slices, not " + dname(k))


@_rt.inline
@_rt.unchecked
def dyn_index(o: _rt.Ptr, k: _rt.Ptr) -> int:
    # box k as sequence o's index: an int or a bool, inlined into each item's read and store
    if not dnum(k) or dwide(k):
        dyn_index_error(o, k)
    return dval(k)


@_rt.unchecked
def pys_dyn_getitem(o: _rt.Ptr, k: _rt.Ptr) -> _rt.Ptr:
    kind = dkind(o)
    if kind == 5:
        return pys_rt_dyn_list_at(o, dyn_index(o, k))
    if kind == 6:
        return _rt.ptr(pys_dict_getitem(dlist(o), _rt.addr(k)))
    if kind == 7:
        t = dlist(o)
        i = dyn_index(o, k)
        n = _rt.get(t, "VTuple.len")
        if i < 0:
            i += n
        if i < 0 or i >= n:
            raise IndexError("tuple index out of range")
        return _rt.ptr(_rt.word(vtuple_items(t), i))
    if kind == 4:
        return pys_dyn_ref(pys_rt_dyntype_str(), _rt.ref(pys_text_get(_rt.as_str(dlist(o)), dyn_index(o, k))))
    raise TypeError("'" + dname(o) + "' object is not subscriptable")


@_rt.unchecked
def pys_dyn_setitem(o: _rt.Ptr, k: _rt.Ptr, v: _rt.Ptr) -> None:
    if dkind(o) == 5:
        pys_rt_dyn_list_store(o, dyn_index(o, k), v, 2)
        return
    if dkind(o) == 6:
        pys_dict_set(dlist(o), _rt.addr(k), _rt.addr(v))
        return
    raise TypeError("'" + dname(o) + "' object does not support item assignment")


@_rt.unchecked
def pys_dyn_delitem(o: _rt.Ptr, k: _rt.Ptr) -> None:
    if dkind(o) == 5:
        pys_list_del(dlist(o), dyn_index(o, k))
        return
    if dkind(o) == 6:
        pys_dict_del(dlist(o), _rt.addr(k))
        return
    raise TypeError("'" + dname(o) + "' object doesn't support item deletion")


@_rt.unchecked
def pys_dyn_contains(o: _rt.Ptr, k: _rt.Ptr) -> int:
    # k in o
    kind = dkind(o)
    if kind == 5:
        # (an __eq__ may change the list: its length is read again at every step)
        l = dlist(o)
        i = 0
        while i < _rt.get(l, "List.len"):
            if pys_rt_dyn_eqitem(pys_rt_dyn_list_at(o, i), k) != 0:
                return 1
            i += 1
        return 0
    if kind == 7:
        t = dlist(o)
        for i in range(_rt.get(t, "VTuple.len")):
            if pys_rt_dyn_eqitem(_rt.ptr(_rt.word(vtuple_items(t), i)), k) != 0:
                return 1
        return 0
    if kind == 6:
        return pys_dict_has(dlist(o), _rt.addr(k))
    if kind == 13 or kind == 14:
        return pys_set_has(dlist(o), _rt.addr(k))  # (a set k as a frozenset of its elements: set_key)
    if kind == 4:
        if dkind(k) != 4:
            raise TypeError("'in <string>' requires string as left operand, not " + dname(k))
        return pys_str_contains(_rt.as_str(dlist(o)), _rt.as_str(dlist(k)))
    if kind != 10 and _rt.null(dyn_iter_hook(o)):
        raise TypeError("argument of type '" + dname(o) + "' is not iterable")
    it = pys_dyn_iter(o)
    v = pys_dyn_next(it)
    while not _rt.null(v):
        if pys_rt_dyn_eqitem(v, k) != 0:
            return 1
        v = pys_dyn_next(it)
    return 0


@_rt.unchecked
def dyn_bound(x: _rt.Ptr, bound: bool) -> int:
    # a slice's bound (or, not bound, its step) that is an Any value: None an omitted one (-2**63, a
    # step's 1), an int or a bool its value (a bound of -2**63 is -2**63 + 1, as the compiler clamps
    # a typed one's), else CPython's TypeError (no object here has __index__)
    k = dkind(x)
    if k == 0:
        return -9223372036854775807 - 1 if bound else 1
    if k != 2 and k != 1:
        raise TypeError("slice indices must be integers or None or have an __index__ method")
    if dwide(x):
        return -9223372036854775807 if _rt.word(dlist(x), 0) < 0 else 9223372036854775807
    if bound and dval(x) == -9223372036854775807 - 1:
        return -9223372036854775807
    return dval(x)


@_rt.unchecked
def pys_dyn_index_bound(x: _rt.Ptr, bound: int) -> int:
    return dyn_bound(x, bound != 0)


@_rt.unchecked
def dyn_method_index(x: _rt.Ptr) -> int:
    # a list method's index: the compiler has called an object's __index__ before the method, and
    # passes the int box it gave. insert and pop take a Py_ssize_t, where index's bounds clamp
    if not dnum(x):
        raise TypeError("'" + dname(x) + "' object cannot be interpreted as an integer")
    if dwide(x):
        raise OverflowError("Python int too large to convert to C ssize_t")
    return dval(x)


@_rt.unchecked
def pys_dyn_list_descriptor(o: _rt.Ptr, method: str) -> None:
    if dkind(o) != 5:
        pys_rt_dyn_type_error(4, method, o)


@_rt.unchecked
def pys_dyn_list_method(o: _rt.Ptr, op: int, a: _rt.Ptr, b: _rt.Ptr, c: _rt.Ptr) -> _rt.Ptr:
    # list box o's method op (0 append, 1 insert, 2 pop, 3 extend, 4 count, 5 index, 6 remove, 7
    # copy, 8 clear, 9 reverse) of arguments a, b and c, null where one is omitted (None is not):
    # the compiler's binder checks arity and keywords. A boxed list and a native one both take
    # them, so that an Any source extends either layout without an unchecked list[Any] payload
    if dkind(o) != 5:
        raise TypeError("expected list, got " + dname(o))
    l = dlist(o)
    if op == 0:
        pys_rt_dyn_list_store(o, 0, a, 0)
        return pys_rt_dyn_none()
    if op == 1:
        pys_rt_dyn_list_store(o, dyn_method_index(a), b, 1)
        return pys_rt_dyn_none()
    if op == 2:
        # (the stored int itself, with its identity)
        i = -1 if _rt.null(a) else dyn_method_index(a)
        if dnative(o):
            return pys_list_pop_identity(l, i, 1)
        return _rt.ptr(pys_list_pop(l, i))
    if op == 3:
        # (each item checked and stored before the next is taken)
        dyn_list_extend(o, a)
        return pys_rt_dyn_none()
    if op >= 4 and op <= 6:
        # count, index and remove, whose queries need not be ints
        start = 0
        stop = 9223372036854775807
        count = 0
        if op == 5:
            if (not _rt.null(b) and not dnum(b)) or (not _rt.null(c) and not dnum(c)):
                raise TypeError("slice indices must be integers or have an __index__ method")
            if not _rt.null(b):
                start = dyn_bound(b, True)
            if not _rt.null(c):
                stop = dyn_bound(c, True)
            if start < 0:
                start += _rt.get(l, "List.len")
                if start < 0:
                    start = 0
            if stop < 0:
                stop += _rt.get(l, "List.len")
                if stop < 0:
                    stop = 0
        i = start
        while i < stop and i < _rt.get(l, "List.len"):
            if pys_rt_dyn_eqitem(pys_rt_dyn_list_at(o, i), a) != 0:
                if op == 5:
                    return pys_dyn_int(i)
                if op == 6:
                    if i < _rt.get(l, "List.len"):  # (an __eq__ may have removed this index)
                        pys_list_del(l, i)
                    return pys_rt_dyn_none()
                count += 1
            i += 1
        if op == 4:
            return pys_dyn_int(count)
        if op == 5:
            pys_rt_not_in_list(_rt.addr(a), "A")
        raise ValueError("list.remove(x): x not in list")
    if op == 7:
        return pys_dyn_ref(pys_rt_dyntype_list(), pys_rt_dyn_list_boxed_slice(o, -9223372036854775807 - 1, -9223372036854775807 - 1, 1))
    if op == 8:
        pys_list_clear(l)
        return pys_rt_dyn_none()
    if op == 9:
        pys_list_reverse(l)
        return pys_rt_dyn_none()
    raise TypeError("unsupported dynamic list method")


@_rt.unchecked
def search_plain(x: _rt.Ptr, left: int) -> int:
    # the count of boxes left to visit after box x, of at most left, where x holds None, a bool, an
    # int, a float, a str or a tuple of these (pys_dyn_search_check's); -1 for any other value, or
    # one of more boxes. Visiting at most left boxes bounds the work and the depth, also for a tuple
    # that holds another many times over
    if left <= 0:
        return -1
    k = dkind(x)
    if k <= 4:
        return left - 1
    if k != 7:
        return -1
    t = _rt.ptr(dval(x))
    left -= 1
    i = 0
    while i < _rt.get(t, "VTuple.len"):
        left = search_plain(_rt.ptr(_rt.word(vtuple_items(t), i)), left)
        if left < 0:
            return -1
        i += 1
    return left


@_rt.cold
@_rt.noinline
@_rt.unchecked
def search_refused(x: _rt.Ptr, want: str) -> None:
    raise TypeError("expected " + want + ", got " + dname(x))


@_rt.unchecked
def pys_dyn_search_check(x: _rt.Ptr, want: str, most: int) -> None:
    # x, an Any value searched for in a typed list of items of type want (#2052), is compared with
    # each item only where it is None, a bool, an int, a float, a str or a tuple of these, of at
    # most most boxes, whose hash agrees with ==: a dict's keys() or items() kept as a list then
    # finds what CPython's view finds. Another value raises the TypeError that its conversion to
    # the item type raised before (the compiler's most admits any value of the item type's shape)
    if search_plain(x, most) < 0:
        search_refused(x, want)


@_rt.unchecked
def pys_dyn_list_check(o: _rt.Ptr, operation: int) -> None:
    # may box o be sliced (operation 0), assigned a slice (1) or have one deleted (2). The compiler
    # makes this check before it calls the bounds' __index__ methods, and passes the ints they give:
    # an augmented assignment may read a str's or tuple's slice before its store is refused
    k = dkind(o)
    if k != 5 and (operation != 0 or (k != 4 and k != 7)):
        pys_rt_dyn_type_error(operation + 1, "", o)  # (formatted without allocating, as above)


@_rt.unchecked
def pys_dyn_list_slice(o: _rt.Ptr, lo: int, hi: int, st: int) -> _rt.Ptr:
    pys_dyn_list_check(o, 0)
    if st == 0:
        raise ValueError("slice step cannot be zero")
    k = dkind(o)
    if k == 5:
        return pys_dyn_ref(pys_rt_dyntype_list(), pys_rt_dyn_list_boxed_slice(o, lo, hi, st))
    if k == 4:
        s = _rt.as_str(dlist(o))
        return pys_dyn_ref(pys_rt_dyntype_str(), _rt.ref(pys_text_slice(s, lo, hi) if st == 1 else pys_text_slice_step(s, lo, hi, st)))
    return pys_dyn_ref(pys_rt_dyntype_tuple(), pys_vtuple_slice(dlist(o), lo, hi, st))


@_rt.unchecked
def pys_dyn_slice_source(value: _rt.Ptr) -> _rt.Ptr:
    # the items of a slice assignment: PySequence_Fast replaces a TypeError only while it takes the
    # first iterator, which the compiler's handler around this call covers where a user iterator
    # may raise; taking the items again, their length hint and their reading stay outside it
    if not dyn_iterable(value):
        raise TypeError("must assign iterable to extended slice")
    k = dkind(value)
    return value if k == 5 or k == 7 else pys_dyn_iter_box(value)


@_rt.unchecked
def pys_dyn_list_set_slice(o: _rt.Ptr, lo: int, hi: int, st: int, value: _rt.Ptr) -> None:
    pys_dyn_list_check(o, 1)
    if st == 0:
        raise ValueError("slice step cannot be zero")
    v = pys_dyn_list(value)
    l = dlist(o)
    if dnative(o):
        step = slice_step(st)
        first = slice_lo(lo, step, _rt.get(l, "List.len"))
        n = slice_count(first, hi, step, _rt.get(l, "List.len"))
        m = _rt.get(v, "List.len")
        if step != 1 and m != n:
            raise ValueError("attempt to assign sequence of size " + str(m) + " to extended slice of size " + str(n))
        # Every replacement is checked before the target changes, after the callbacks that made
        # them have run. The scratch native list has the original's int slots and scanned
        # identity companion
        for i in range(m):
            dyn_list_slot(o, _rt.ptr(_rt.word(_rt.getp(v, "List.a"), i)))
        native = pys_list_new_atomic(m)
        for i in range(m):
            item = _rt.ptr(_rt.word(_rt.getp(v, "List.a"), i))
            pys_list_append_identity(native, -9223372036854775807 - 1 if dwide(item) else dval(item), item, 1)
        v = native
    pys_list_set_slice(l, lo, hi, st, v)


@_rt.unchecked
def pys_dyn_list_del_slice(o: _rt.Ptr, lo: int, hi: int, st: int) -> None:
    pys_dyn_list_check(o, 2)
    pys_list_del_slice(dlist(o), lo, hi, st)


@_rt.cold
@_rt.noinline
@_rt.unchecked
def dyn_slice_key(lo: _rt.Ptr, hi: _rt.Ptr, st: _rt.Ptr) -> None:
    # a dict's KeyError of slice(lo, hi, st), which no dict holds as a key, once the slice is hashed
    # as CPython 3.12's are: its start, stop and step in turn (an unhashable one's TypeError, an
    # object's __hash__). The message is the KeyError's own text, as pys_fail takes one
    pys_dyn_hash(lo)
    pys_dyn_hash(hi)
    pys_dyn_hash(st)
    a = _rt.ref("A")
    m = "KeyError: slice(" + pys_repr(_rt.addr(lo), a) + ", " + pys_repr(_rt.addr(hi), a) + ", " + pys_repr(_rt.addr(st), a) + ")"
    pys_fail(_rt.offset(_rt.ref(m), _rt.sizeof("Str")))


@_rt.unchecked
def pys_dyn_slice(o: _rt.Ptr, lo: _rt.Ptr, hi: _rt.Ptr, st: _rt.Ptr) -> _rt.Ptr:
    # o[lo:hi:st] of an Any value, with its bounds and step as Any values (None where omitted), as
    # CPython's sequences take the slice: a str's, list's or tuple's items, a new value of its type
    # (all of a str or tuple is itself), the step converted first, as PySlice_Unpack does
    k = dkind(o)
    if k == 6:
        dyn_slice_key(lo, hi, st)
    if k != 4 and k != 5 and k != 7:
        raise TypeError("'" + dname(o) + "' object is not subscriptable")
    s = dyn_bound(st, False)
    if s == 0:
        raise ValueError("slice step cannot be zero")
    a = dyn_bound(lo, True)
    z = dyn_bound(hi, True)
    return pys_dyn_list_slice(o, a, z, s)


@_rt.unchecked
def pys_dyn_update(d: _rt.Ptr, x: _rt.Ptr) -> None:
    # d.update(x) of a dict of Any values: another dict's items, else x's items, each an iterable of
    # two, whose items it takes as CPython's dict.update does (a dict's are its keys), with its
    # messages for one of another length, or no iterable
    if dkind(x) == 6:
        pys_dict_update(d, dlist(x))
        return
    it = pys_dyn_iter(x)
    n = 0
    e = pys_dyn_next(it)
    while not _rt.null(e):
        if not dyn_iterable(e):
            raise TypeError("cannot convert dictionary update sequence element #" + str(n) + " to a sequence")
        # PySequence_Fast takes a builtin list or tuple itself; of another iterable it makes a list
        # of the iterator's items, calling that iterator's __iter__ and length hint, not the pair's
        k = dkind(e)
        kv = pys_dyn_list(e if k == 5 or k == 7 else pys_dyn_iter_box(e))
        if _rt.get(kv, "List.len") != 2:
            raise ValueError("dictionary update sequence element #" + str(n) + " has length "
                             + str(_rt.get(kv, "List.len")) + "; 2 is required")
        pys_dict_set(d, _rt.word(_rt.getp(kv, "List.a"), 0), _rt.word(_rt.getp(kv, "List.a"), 1))
        n += 1
        e = pys_dyn_next(it)


# ---------- dynamic values: iteration ----------
# Builtin iterators (DynIter, a box of kind 10) retain the original container and read its live
# items. Exhaustion is sticky, and releases that container. A custom iterator can recover after
# StopIteration; its __next__ therefore receives every next() call, even after it returned null.
# runtime.c keeps a new DynIter's allocation (pys_rt_dyniter_new, which keeps its struct in the
# layout tools/check_runtime.py compares with RTRECORDS), the iterators' DynTypes (pys_rt_dyntype_iter:
# 0 list, 1 tuple, 2 dict keys, 3 str, 4 set, 5 a list's reversed, 6 a dict's, 7 another reversed,
# 8 range) and the calls of a class's __iter__ and __next__ through its DynType (pys_rt_dyn_user_*),
# user code's boundaries.


def pys_rt_dyniter_new(o: _rt.Ptr, reverse: int) -> _rt.Ptr: ...
def pys_rt_dyntype_iter(which: int) -> _rt.Ptr: ...
def pys_rt_dyn_user_iter(o: _rt.Ptr) -> _rt.Ptr: ...
def pys_rt_dyn_user_next(o: _rt.Ptr) -> _rt.Ptr: ...


@_rt.inline
@_rt.unchecked
def dyn_builtin_iterable(o: _rt.Ptr) -> bool:
    # a list, tuple, dict, str, set or frozenset
    k = dkind(o)
    return (k >= 4 and k <= 7) or k == 13 or k == 14


@_rt.unchecked
def pys_dyn_iter_check(o: _rt.Ptr) -> _rt.Ptr:
    # what iter() returned, which must be an iterator
    if dkind(o) != 10 and _rt.null(dyn_next_hook(o)):
        pys_rt_dyn_type_error(5, "", o)  # (formatted without allocating: RUNTIME gives it no A)
    return o


@_rt.unchecked
def dyn_builtin_iter(o: _rt.Ptr, reverse: int) -> _rt.Ptr:
    it = pys_rt_dyniter_new(o, reverse)
    k = dkind(o)
    if k == 6:
        _rt.set(it, "DynIter.used", _rt.get(dlist(o), "Dict.len"))
        if reverse != 0:
            _rt.set(it, "DynIter.i", _rt.get(dlist(o), "Dict.n") - 1)
    elif k == 13 or k == 14:
        # (its slots from the first: CPython's set iterator, which no reversed() makes)
        _rt.set(it, "DynIter.used", _rt.get(dlist(o), "Set.len"))
    elif reverse != 0:
        if k == 5:
            _rt.set(it, "DynIter.i", _rt.get(dlist(o), "List.len") - 1)
        elif k == 7:
            _rt.set(it, "DynIter.i", _rt.get(dlist(o), "VTuple.len") - 1)
        else:
            _rt.set(it, "DynIter.i", len(_rt.as_str(dlist(o))))
    return it


@_rt.unchecked
def pys_dyn_iter_box(o: _rt.Ptr) -> _rt.Ptr:
    # iter(o)
    k = dkind(o)
    if k == 10:
        return o
    if dyn_builtin_iterable(o):
        which = 0 if k == 5 else 1 if k == 7 else 2 if k == 6 else 4 if k == 13 or k == 14 else 3
        return pys_dyn_ref(pys_rt_dyntype_iter(which), dyn_builtin_iter(o, 0))
    if not _rt.null(dyn_iter_hook(o)):
        return pys_dyn_iter_check(pys_rt_dyn_user_iter(o))
    pys_rt_dyn_type_error(6, "", o)
    return o


@_rt.unchecked
def pys_dyn_iter(o: _rt.Ptr) -> _rt.Ptr:
    # the DynIter that a for loop over o reads
    if dkind(o) == 10:
        return _rt.ptr(dval(o))
    if dyn_builtin_iterable(o):
        return dyn_builtin_iter(o, 0)
    o = pys_dyn_iter_box(o)
    if dkind(o) == 10:
        return _rt.ptr(dval(o))
    return pys_rt_dyniter_new(o, 0)


@_rt.unchecked
def pys_dyn_next_box(o: _rt.Ptr) -> _rt.Ptr:
    # next(o)'s item, or null at the end
    if dkind(o) == 10:
        return pys_dyn_next(_rt.ptr(dval(o)))
    if not _rt.null(dyn_next_hook(o)):
        return pys_rt_dyn_user_next(o)
    pys_rt_dyn_type_error(7, "", o)
    return o


@_rt.unchecked
def dyn_iter_done(it: _rt.Ptr) -> _rt.Ptr:
    # exhausted, which releases the container
    _rt.set(it, "DynIter.done", 1)
    _rt.setp(it, "DynIter.o", _rt.nil())
    return _rt.nil()


@_rt.unchecked
def pys_dyn_next(it: _rt.Ptr) -> _rt.Ptr:
    # the next item, or null at the end
    if _rt.get(it, "DynIter.done") != 0:
        return _rt.nil()
    if _rt.get(it, "DynIter.range") != 0:
        if _rt.get(it, "DynIter.left") == 0:
            _rt.set(it, "DynIter.done", 1)
            return _rt.nil()
        cur = _rt.get(it, "DynIter.i")
        _rt.set(it, "DynIter.left", _rt.wrap_sub(_rt.get(it, "DynIter.left"), 1))
        _rt.set(it, "DynIter.i", _rt.wrap_add(cur, _rt.get(it, "DynIter.step")))
        return pys_dyn_int(cur)
    o = _rt.getp(it, "DynIter.o")
    if not _rt.null(dyn_next_hook(o)):
        return pys_rt_dyn_user_next(o)
    k = dkind(o)
    i = _rt.get(it, "DynIter.i")
    step = -1 if _rt.get(it, "DynIter.reverse") != 0 else 1
    if k == 5:
        if i >= 0 and i < _rt.get(dlist(o), "List.len"):
            v = pys_rt_dyn_list_at(o, i)
            _rt.set(it, "DynIter.i", i + step)
            return v
    elif k == 7:
        t = dlist(o)
        if i >= 0 and i < _rt.get(t, "VTuple.len"):
            _rt.set(it, "DynIter.i", i + step)
            return _rt.ptr(_rt.word(vtuple_items(t), i))
    elif k == 6:
        d = dlist(o)
        if _rt.get(it, "DynIter.used") != _rt.get(d, "Dict.len"):
            _rt.set(it, "DynIter.used", -1)  # a size error stays an error even if the size is restored
        # A size error stays live, but a keys-changed error exhausts the iterator. The count is
        # checked here, after an entry is found, so both directions release their source before
        # raising, as CPython does
        used = _rt.get(it, "DynIter.used")
        e = pys_dict_prev(d, i, used, -1) if step < 0 else pys_dict_next(d, i, used, -1)
        if e >= 0:
            if _rt.get(it, "DynIter.count") >= used:
                dyn_iter_done(it)
                raise RuntimeError("dictionary keys changed during iteration")
            _rt.set(it, "DynIter.i", e + step)
            _rt.set(it, "DynIter.count", _rt.get(it, "DynIter.count") + 1)
            return _rt.ptr(_rt.word(_rt.getp(d, "Dict.keys"), e))
    elif k == 4:
        s = _rt.as_str(dlist(o))
        if step < 0:
            if i > 0:
                i = pys_text_prev(s, i)
                _rt.set(it, "DynIter.i", i)
                return pys_dyn_ref(pys_rt_dyntype_str(), _rt.ref(pys_text_at(s, i)))
        elif i < len(s):
            c = pys_text_at(s, i)
            _rt.set(it, "DynIter.i", pys_text_next(s, i))
            return pys_dyn_ref(pys_rt_dyntype_str(), _rt.ref(c))
    elif k == 13 or k == 14:
        # CPython's setiter_iternext: a change of size is an error, which stays one even if the size
        # is restored; else the element of the next slot that holds one, from where the last was
        st = dlist(o)
        if _rt.get(it, "DynIter.used") != _rt.get(st, "Set.len"):
            _rt.set(it, "DynIter.used", -1)
            raise RuntimeError("Set changed size during iteration")
        mask = _rt.get(st, "Set.mask")
        while i <= mask and _rt.word(_rt.getp(st, "Set.hs"), i) == -1:
            i += 1
        _rt.set(it, "DynIter.i", i)
        if i <= mask:
            _rt.set(it, "DynIter.i", i + 1)
            return _rt.ptr(_rt.word(_rt.getp(st, "Set.keys"), i))
    else:
        return pys_dyn_next_box(o)
    return dyn_iter_done(it)


@_rt.unchecked
def pys_dyn_reversed(o: _rt.Ptr) -> _rt.Ptr:
    if not dyn_builtin_iterable(o) or dset(o):
        pys_rt_dyn_type_error(8, "", o)
    k = dkind(o)
    return pys_dyn_ref(pys_rt_dyntype_iter(5 if k == 5 else 6 if k == 6 else 7), dyn_builtin_iter(o, 1))


@_rt.unchecked
def pys_dyn_range_iter(start: int, stop: int, step: int, reverse: int) -> _rt.Ptr:
    n = pys_range_len(start, stop, step)
    it = pys_rt_dyniter_new(_rt.nil(), 0)
    _rt.set(it, "DynIter.range", 1)
    _rt.set(it, "DynIter.left", n)
    _rt.set(it, "DynIter.i", _rt.wrap_add(start, _rt.wrap_mul(_rt.wrap_sub(n, 1), step)) if reverse != 0 and n != 0 else start)
    _rt.set(it, "DynIter.step", _rt.wrap_sub(0, step) if reverse != 0 else step)
    return pys_dyn_ref(pys_rt_dyntype_iter(8), it)


# ---------- dynamic values: what drives an iterator ----------
# list(x), the strs that str.join() takes, unpacking and a list's extend by any iterable. A class's
# __len__ gives the length hint (runtime.c's pys_rt_dyn_user_len, below zero where it declined with
# a TypeError), which runs after __iter__ and its check, as CPython's list() runs them.


def pys_rt_dyn_user_len(o: _rt.Ptr) -> int: ...


@_rt.unchecked
def pys_dyn_list(o: _rt.Ptr) -> _rt.Ptr:
    # a new list of o's items
    it = pys_dyn_iter(o)  # (__iter__ and its validation precede __len__'s hint)
    k = dkind(o)
    if not _rt.null(dyn_len_hook(o)):
        cap = pys_rt_dyn_user_len(o)
    elif k == 5:
        cap = _rt.get(dlist(o), "List.len")
    elif k == 13 or k == 14:
        cap = _rt.get(dlist(o), "Set.len")
    else:
        cap = 0
    if cap < 0:
        cap = 0  # (a TypeError in a length hint is declined, unlike a negative __len__)
    if cap > 1152921504606846975:  # (INT64_MAX / 8)
        raise MemoryError
    l = pys_list_new(cap)
    x = pys_dyn_next(it)
    while not _rt.null(x):
        pys_list_append(l, _rt.addr(x))
        x = pys_dyn_next(it)
    return l


@_rt.unchecked
def pys_dyn_strs(o: _rt.Ptr) -> _rt.Ptr:
    # the strs of o, which str.join() takes. PySequence_Fast first obtains an iterator, then
    # materializes that iterator: the second __iter__ and length hint belong to the iterator, not
    # the original iterable, and builtin lists and tuples need no protocol calls. The items are
    # checked only after all are taken; the private fresh list's slots can then hold the strs
    if not dyn_iterable(o):
        raise TypeError("can only join an iterable")
    k = dkind(o)
    l = pys_dyn_list(o if k == 5 or k == 7 else pys_dyn_iter_box(o))
    i = 0
    while i < _rt.get(l, "List.len"):
        x = _rt.ptr(_rt.word(_rt.getp(l, "List.a"), i))
        if dkind(x) != 4:
            raise TypeError("sequence item " + str(i) + ": expected str instance, " + dname(x) + " found")
        _rt.put(_rt.getp(l, "List.a"), i, dval(x))
        i += 1
    return l


@_rt.unchecked
def pys_dyn_unpack(o: _rt.Ptr, n: int) -> _rt.Ptr:
    # a, b = o: o's items, which must be n, all taken before the first is stored (CPython's
    # unpack_iterable)
    if not dyn_iterable(o):
        raise TypeError("cannot unpack non-iterable " + dname(o) + " object")
    t = pys_alloc(_rt.sizeof("VTuple") + n * 8)
    _rt.set(t, "VTuple.len", n)
    it = pys_dyn_iter(o)
    k = 0
    x = pys_dyn_next(it)
    while not _rt.null(x):
        if k == n:
            raise ValueError("too many values to unpack (expected " + str(n) + ")")
        _rt.put(vtuple_items(t), k, _rt.addr(x))
        k += 1
        x = pys_dyn_next(it)
    if k < n:
        raise ValueError("not enough values to unpack (expected " + str(n) + ", got " + str(k) + ")")
    return t


# ---- dynamic values: argument binding. A call with *args or **kwargs packs its arguments in a
# fresh list and dict of boxes (the boxes themselves: no typed storage is reinterpreted), and an
# adapter binds them to its function's parameters (pys_dyn_bind). An error that names the callee
# or a key calls the program's functions for their text, which runtime.c's pys_rt_dyn_call_text
# calls (user code: only once the error is known, after every argument is evaluated)


def pys_rt_dyn_call_text(convert: _rt.Ptr, value: _rt.Ptr) -> str: ...


@_rt.unchecked
def pys_dyn_star_extend(dest: _rt.Ptr, source: _rt.Ptr, callee: _rt.Ptr, name: _rt.Ptr) -> None:
    # f(*source): source's items appended to dest. A null name is a list display's *source
    if not dyn_iterable(source):
        if _rt.null(name):
            raise TypeError("Value after * must be an iterable, not " + dname(source))
        raise TypeError(pys_rt_dyn_call_text(name, callee) + " argument after * must be an iterable, not " + dname(source))
    k = dkind(source)
    if k == 5:
        n = _rt.get(dlist(source), "List.len")
        for i in range(n):
            pys_list_append(dest, _rt.addr(pys_rt_dyn_list_at(source, i)))
        return
    if k == 7:
        t = dlist(source)
        for i in range(_rt.get(t, "VTuple.len")):
            pys_list_append(dest, _rt.word(vtuple_items(t), i))
        return
    it = pys_dyn_iter(source)  # (__iter__ and its validation precede the length hint)
    if not _rt.null(dyn_len_hook(source)) and pys_rt_dyn_user_len(source) > 1152921504606846975:
        raise MemoryError
    x = pys_dyn_next(it)
    while not _rt.null(x):
        pys_list_append(dest, _rt.addr(x))
        x = pys_dyn_next(it)


@_rt.unchecked
def dyn_kw_duplicate(callee: _rt.Ptr, name: _rt.Ptr, key: _rt.Ptr, stringify: _rt.Ptr) -> None:
    # CPython formats the callee before the key; either can raise
    who = pys_rt_dyn_call_text(name, callee)
    keyname = _rt.as_str(dlist(key)) if dkind(key) == 4 else pys_rt_dyn_call_text(stringify, key)
    raise TypeError(who + " got multiple values for keyword argument '" + keyname + "'")


@_rt.unchecked
def pys_dyn_kw_merge(dest: _rt.Ptr, source: _rt.Ptr, callee: _rt.Ptr, name: _rt.Ptr, stringify: _rt.Ptr) -> None:
    # f(**source): source's entries merged into dest. ** takes builtin dicts; another mapping is
    # an explicit boundary. An entry merges with its stored hash (hashing it again would call
    # __hash__), and keys that are not strs are rejected only once every mapping has merged
    # (pys_dyn_bind), as CPython's CALL_FUNCTION_EX does
    if dkind(source) != 6:
        if dkind(source) == 8:
            raise NotImplementedError("dynamic ** calls require builtin dict mappings")
        raise TypeError(pys_rt_dyn_call_text(name, callee) + " argument after ** must be a mapping, not " + dname(source))
    src = dlist(source)
    if _rt.get(src, "Dict.len") == 0:
        return
    empty = _rt.get(dest, "Dict.len") == 0
    if empty and pys_rt_dclean(src) != 0:
        pys_rt_dretable(dest, src)
        return
    size = _rt.get(dest, "Dict.size")
    if (size if size != 0 else 8) * 2 // 3 < _rt.get(src, "Dict.len"):
        pys_rt_dbuild(dest, dest, pys_rt_keysize(((_rt.get(dest, "Dict.len") + _rt.get(src, "Dict.len")) * 3 + 1) // 2))
    used = _rt.get(src, "Dict.len")
    e = 0
    while e < _rt.get(src, "Dict.n"):
        if dict_live(src, e):
            key = _rt.word(_rt.getp(src, "Dict.keys"), e)
            value = _rt.word(_rt.getp(src, "Dict.vals"), e)
            h = _rt.word(_rt.getp(src, "Dict.hs"), e)  # (comparisons can replace the source's table)
            # CPython's _PyDict_MergeEx looks a key up in a destination that had entries, then
            # insertdict looks it up again, and a second comparison can run code or answer
            # otherwise. A destination empty at first is merged without the first look
            if not empty and pys_rt_dfind(dest, key, h) >= 0:
                dyn_kw_duplicate(callee, name, _rt.ptr(key), stringify)
            pys_rt_dset(dest, key, h, value)
            if _rt.get(src, "Dict.len") != used:
                raise RuntimeError("dict mutated during update")
        e += 1


@_rt.unchecked
def dyn_param_find(names: str, starts: _rt.Ptr, np: int, key: str) -> int:
    # the index of the parameter named key, or -1
    for j in range(np):
        n = _rt.word(starts, j + 1) - _rt.word(starts, j) - (1 if j + 1 < np else 0)
        if len(key) == n and _rt.cmp(str_bytes(key), _rt.offset(str_bytes(names), _rt.word(starts, j)), n) == 0:
            return j
    return -1


@_rt.unchecked
def dyn_param_name(names: str, starts: _rt.Ptr, np: int, j: int) -> str:
    return pys_str(_rt.offset(str_bytes(names), _rt.word(starts, j)), _rt.word(starts, j + 1) - _rt.word(starts, j) - (1 if j + 1 < np else 0))


@_rt.unchecked
def dyn_kw_name(kw: _rt.Ptr, e: int) -> str:
    # the str of keyword entry e, whose key is a str box
    return _rt.as_str(dlist(_rt.ptr(_rt.word(_rt.getp(kw, "Dict.keys"), e))))


@_rt.unchecked
def dyn_kw_unexpected(kw: _rt.Ptr, fname: str, names: str, starts: _rt.Ptr, np: int, posonly: int, key: str) -> None:
    # the TypeError for keyword key, which names no parameter or a positional-only one: if any
    # keyword names a positional-only parameter, those, in the signature's order
    po = 0
    for e in range(_rt.get(kw, "Dict.n")):
        if dict_live(kw, e):
            index = dyn_param_find(names, starts, np, dyn_kw_name(kw, e))
            if index >= 0 and index < posonly:
                po += 1
    if po == 0:
        raise TypeError(fname + "() got an unexpected keyword argument '" + key + "'")
    m = fname + "() got some positional-only arguments passed as keyword arguments: '"
    added = 0
    for index in range(posonly):
        for e in range(_rt.get(kw, "Dict.n")):
            if dict_live(kw, e) and dyn_param_find(names, starts, np, dyn_kw_name(kw, e)) == index:
                if added != 0:
                    m = m + ", "
                added += 1
                m = m + dyn_param_name(names, starts, np, index)
                break
    raise TypeError(m + "'")


@_rt.unchecked
def plural(n: int) -> str:
    return "" if n == 1 else "s"


@_rt.unchecked
def pys_dyn_bind(pos: _rt.Ptr, kw: _rt.Ptr, fname: str, names: str, required: str, npos: int, posonly: int, own: int, off: int) -> _rt.Ptr:
    # a fixed signature's arguments in slots, null where none was given. names has every
    # parameter's name, each but the last followed by a 1 byte; required has 1 for a parameter
    # that is required and 0 for one with a default. npos and posonly are parameter indices, the
    # own slots (a receiver, an environment) are filled already, and off adjusts the counts in
    # messages for a classmethod's omitted cls (+1) or a closure's environment (-1). The adapter
    # supplies the defaults and calls its compiled function
    np = len(required)
    if np > 1152921504606846974:
        pys_rt_oom()
    starts = pys_alloc_atomic((np + 1) * 8)
    count = 1
    _rt.put(starts, 0, 0)
    nb = str_bytes(names)
    for i in range(len(names)):
        if _rt.byte_at(nb, i) == 1 and count < np:
            _rt.put(starts, count, i + 1)
            count += 1
    _rt.put(starts, np, len(names))
    bound = pys_list_new(np)
    _rt.set(bound, "List.len", np)
    b = _rt.getp(bound, "List.a")
    i = 0
    while i < _rt.get(pos, "List.len") and i + own < npos:
        _rt.put(b, i + own, _rt.word(_rt.getp(pos, "List.a"), i))
        i += 1
    # CPython checks that every keyword is a str before it matches any to a parameter
    for e in range(_rt.get(kw, "Dict.n")):
        if dict_live(kw, e) and dkind(_rt.ptr(_rt.word(_rt.getp(kw, "Dict.keys"), e))) != 4:
            raise TypeError("keywords must be strings")
    for e in range(_rt.get(kw, "Dict.n")):
        if dict_live(kw, e):
            key = dyn_kw_name(kw, e)
            j = dyn_param_find(names, starts, np, key)
            if j < 0 or j < posonly:
                dyn_kw_unexpected(kw, fname, names, starts, np, posonly, key)
            if j < own or _rt.word(b, j) != 0:
                raise TypeError(fname + "() got multiple values for argument '" + key + "'")
            _rt.put(b, j, _rt.word(_rt.getp(kw, "Dict.vals"), e))
    rb = str_bytes(required)
    given = _rt.get(pos, "List.len") + own
    if given > npos:
        defaults = 0
        kwgiven = 0
        for j in range(npos):
            if _rt.byte_at(rb, j) != ord("1"):
                defaults += 1
        for j in range(npos, np):
            if _rt.word(b, j) != 0:
                kwgiven += 1
        if defaults != 0:
            m = fname + "() takes from " + str(npos + off - defaults) + " to " + str(npos + off) + " positional arguments but " + str(given + off)
        else:
            m = fname + "() takes " + str(npos + off) + " positional argument" + plural(npos + off) + " but " + str(given + off)
        if kwgiven != 0:
            m = m + " positional argument" + plural(given + off) + " (and " + str(kwgiven) + " keyword-only argument" + plural(kwgiven) + ")"
        raise TypeError(m + (" was given" if given + off == 1 and kwgiven == 0 else " were given"))
    for kind in range(2):
        missing = 0
        for j in range(own, np):
            if _rt.word(b, j) == 0 and _rt.byte_at(rb, j) == ord("1") and (j < npos) == (kind == 0):
                missing += 1
        if missing != 0:
            m = fname + "() missing " + str(missing) + " required " + ("keyword-only" if kind != 0 else "positional") + " argument" + plural(missing) + ": "
            added = 0
            for j in range(own, np):
                if _rt.word(b, j) == 0 and _rt.byte_at(rb, j) == ord("1") and (j < npos) == (kind == 0):
                    if added != 0 and added + 1 == missing:
                        m = m + (" and " if missing == 2 else ", and ")
                    elif added != 0:
                        m = m + ", "
                    m = m + "'" + dyn_param_name(names, starts, np, j) + "'"
                    added += 1
            raise TypeError(m)
    return bound


@_rt.unchecked
def dyn_list_extend(a: _rt.Ptr, b: _rt.Ptr) -> None:
    # list box a's extend() by b: a list's items (as many as it had: even two wrappers of one list
    # extend only its original items), a tuple's, or any iterable's, each stored before the next is
    # asked for
    kb = dkind(b)
    if kb == 5:
        if _rt.addr(dtype(a)) == _rt.addr(dtype(b)):
            pys_list_extend(dlist(a), dlist(b))
            return
        n = _rt.get(dlist(b), "List.len")
        for i in range(n):
            pys_rt_dyn_list_store(a, 0, pys_rt_dyn_list_at(b, i), 0)
        return
    if kb == 7:
        t = dlist(b)
        for i in range(_rt.get(t, "VTuple.len")):
            pys_rt_dyn_list_store(a, 0, _rt.ptr(_rt.word(vtuple_items(t), i)), 0)
        return
    it = pys_dyn_iter(b)
    if not _rt.null(dyn_len_hook(b)) and pys_rt_dyn_user_len(b) > 1152921504606846975:
        raise MemoryError
    x = pys_dyn_next(it)
    while not _rt.null(x):
        pys_rt_dyn_list_store(a, 0, x, 0)
        x = pys_dyn_next(it)


# ---------- dynamic values: int(), float(), floor/ceil/trunc, and a set's methods by an Any value ----------
# int(x), float(x) and math.floor/ceil/trunc(x) of a builtin box; and the methods of a set of Any
# values (descriptor A, every boxed set's table) whose argument is an Any value o, chosen by o's
# box as the typed methods take a set, a dict or a list of items: a set's or a frozenset's table
# is merged or walked as setobject.c takes another set, a dict's keys with their hashes where
# CPython's method takes a dict so (update, difference, symmetric_difference), and any other
# iterable's items as the list of them (pys_dyn_list).


def pys_float_str(s: str) -> float: ...


@_rt.unchecked
def pys_dyn_int_of(x: _rt.Ptr) -> int:
    k = dkind(x)
    if k == 1 or k == 2:
        if dwide(x):
            raise OverflowError("Python int too large to convert to C long")
        return dval(x)
    if k == 3:
        return pys_f2i(_rt.bits_float(dval(x)))
    if k == 4:
        return pys_int_str(_rt.as_str(dlist(x)), 10)
    raise TypeError("int() argument must be a string, a bytes-like object or a real number, not '" + dname(x) + "'")


@_rt.unchecked
def pys_dyn_big_of(x: _rt.Ptr) -> tuple[int, _rt.Ptr]:
    k = dkind(x)
    if k == 1 or k == 2:
        return dlo(x), dhi(x)
    if k == 3:
        lo, hi = pys_big_from_float(_rt.bits_float(dval(x)))
        return lo, hi
    if k == 4:
        lo, hi = pys_big_from_str(_rt.as_str(dlist(x)), 10)
        return lo, hi
    raise TypeError("int() argument must be a string, a bytes-like object or a real number, not '" + dname(x) + "'")


@_rt.unchecked
def pys_dyn_int_box_of(x: _rt.Ptr) -> _rt.Ptr:
    if dkind(x) == 2:
        return x
    lo, hi = pys_dyn_big_of(x)
    return pys_dyn_big(lo, hi)


@_rt.unchecked
def pys_dyn_float_of(x: _rt.Ptr) -> float:
    k = dkind(x)
    if k == 1 or k == 2:
        return pys_big_float(dlo(x), dhi(x))
    if k == 3:
        return _rt.bits_float(dval(x))
    if k == 4:
        return pys_float_str(_rt.as_str(dlist(x)))
    raise TypeError("float() argument must be a string or a real number, not '" + dname(x) + "'")


@_rt.unchecked
def pys_dyn_real_of(x: _rt.Ptr) -> float:
    # a builtin box as PyFloat_AsDouble() takes it: a number
    k = dkind(x)
    if k == 1 or k == 2:
        return pys_big_float(dlo(x), dhi(x))
    if k == 3:
        return _rt.bits_float(dval(x))
    raise TypeError("must be real number, not " + dname(x))


@_rt.unchecked
def pys_dyn_rounding(x: _rt.Ptr, mode: int, promote: int) -> _rt.Ptr:
    # math.floor(x) (mode 0), math.ceil(x) (1) and math.trunc(x) (2) of a builtin box: an int
    # itself, a bool's 0 or 1, a float's integer below, above or toward 0 (exact past 64 bits where
    # promote, else as the typed functions give it), else CPython's TypeError
    k = dkind(x)
    if k == 2:
        return x
    if k == 1:
        return pys_dyn_int(dval(x))
    if k == 3:
        d = _rt.bits_float(dval(x))
        if promote != 0:
            lo, hi = pys_big_from_float(_rt.ffloor(d) if mode == 0 else _rt.fceil(d) if mode == 1 else _rt.ftrunc(d))
            return pys_dyn_big(lo, hi)
        return pys_dyn_int(pys_floor(d) if mode == 0 else pys_ceil(d) if mode == 1 else pys_m_trunc(d))
    if mode == 2:
        raise TypeError("type " + dname(x) + " doesn't define __trunc__ method")
    raise TypeError("must be real number, not " + dname(x))


def pys_set_update_dyn(s: _rt.Ptr, o: _rt.Ptr) -> None:
    # s.update(o) by an Any value: a set's table, a dict's keys, a list's or a tuple's items, or
    # any other iterable's, each added before the next is asked for, as CPython's set_update_internal
    # does: the items before a raise stay (#1841)
    if dset(o):
        pys_set_update(s, dlist(o))
    elif dkind(o) == 6:
        pys_set_update_dict(s, dlist(o))
    elif dkind(o) == 5 or dkind(o) == 7:
        pys_set_update_list(s, pys_dyn_list(o))
    else:
        it = pys_dyn_iter(o)
        x = pys_dyn_next(it)
        while not _rt.null(x):
            k = _rt.addr(x)
            set_add(s, k, set_hash(s, k))
            x = pys_dyn_next(it)


def pys_set_union_more_dyn(r: _rt.Ptr, s: _rt.Ptr, o: _rt.Ptr) -> None:
    # s.union(..., o, ...) into r, the union so far: not s itself, which set_union skips
    if not dset(o) or _rt.addr(dlist(o)) != _rt.addr(s):
        pys_set_update_dyn(r, o)


def pys_set_isub_dyn(s: _rt.Ptr, o: _rt.Ptr) -> None:
    # s.difference_update(o) by an Any value: as pys_set_update_dyn takes o's items, each
    # discarded before the next is asked for (set_difference_update_internal)
    if dset(o):
        pys_set_isub(s, dlist(o))
    elif dkind(o) == 5 or dkind(o) == 7 or dkind(o) == 6:
        pys_set_isub_list(s, pys_dyn_list(o))
    else:
        it = pys_dyn_iter(o)
        x = pys_dyn_next(it)
        while not _rt.null(x):
            k = _rt.addr(x)
            set_discard(s, k, set_hash(s, k))
            x = pys_dyn_next(it)
        set_shrink(s)


def pys_set_ixor_dyn(s: _rt.Ptr, o: _rt.Ptr) -> None:
    if dset(o):
        pys_set_ixor(s, dlist(o))
    elif dkind(o) == 6:
        pys_set_ixor_dict(s, dlist(o))
    else:
        pys_set_ixor_list(s, pys_dyn_list(o))


def pys_set_and_dyn(s: _rt.Ptr, o: _rt.Ptr) -> _rt.Ptr:
    return pys_set_and(s, dlist(o)) if dset(o) else pys_set_and_list(s, pys_dyn_list(o))


def pys_set_sub_dyn(s: _rt.Ptr, o: _rt.Ptr) -> _rt.Ptr:
    if dset(o):
        return pys_set_sub(s, dlist(o))
    if dkind(o) == 6:
        return pys_set_sub_dict(s, dlist(o))
    r = pys_set_copy(s)  # (before o's items are taken, as set_copy_and_difference copies s first)
    pys_set_isub_list(r, pys_dyn_list(o))
    return r


def pys_set_xor_dyn(s: _rt.Ptr, o: _rt.Ptr) -> _rt.Ptr:
    if dset(o):
        return pys_set_xor(s, dlist(o))
    if dkind(o) == 6:
        return pys_set_xor_dict(s, dlist(o))
    return pys_set_xor_list(s, pys_dyn_list(o))


def pys_set_le_dyn(s: _rt.Ptr, o: _rt.Ptr) -> int:
    return pys_set_cmp(s, dlist(o), 1) if dset(o) else pys_set_le_list(s, pys_dyn_list(o))


def pys_set_ge_dyn(s: _rt.Ptr, o: _rt.Ptr) -> int:
    return pys_set_cmp(s, dlist(o), 3) if dset(o) else pys_set_ge_list(s, pys_dyn_list(o))


def pys_set_isdisjoint_dyn(s: _rt.Ptr, o: _rt.Ptr) -> int:
    return pys_set_isdisjoint(s, dlist(o)) if dset(o) else pys_set_isdisjoint_list(s, pys_dyn_list(o))


def pys_set_frozen_dyn(o: _rt.Ptr, kind: int) -> _rt.Ptr:
    # frozenset(o): o's own frozenset where it holds one, as CPython's frozenset() gives an exact
    # frozenset itself, else a new one of o's elements (kind: descriptor A), as set(o)
    if dkind(o) == 14:
        return dlist(o)
    r = pys_set_new(kind)
    pys_set_update_dyn(r, o)
    return r
