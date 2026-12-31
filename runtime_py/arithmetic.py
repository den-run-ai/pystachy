"""Promoting ints and arithmetic: a part of the runtime written in the subset, which runtime.py names.

Sections:
    promoting ints (# pystachy: python-int, docs/python-int.md)
    dynamic values: arithmetic
    floats and ints: division, conversion, rounding, comparison

tools/split_runtime.py writes this docstring and the imports below it from its table of
sections; run it with --fix after adding a section or using a name of another part.
"""
import math

import _rt

from runtime_py.scalars import (
    pys_floordiv, pys_idiv, pys_int_bit_count, pys_int_bit_length, pys_mod, pys_pow, pys_powmod,
    pys_round_int, pys_shl, pys_shr,
)
from runtime_py.text import pys_format_bigdigits, pys_format_float, pys_format_int, pys_str_int
from runtime_py.lists import (
    pys_alloc, pys_alloc_atomic, pys_dyn_big, pys_list_add, pys_list_append, pys_list_imul,
    pys_list_mul, pys_list_new, pys_rt_lbig,
)
from runtime_py.sets import (
    pys_mpz_cmp, pys_mpz_hash, pys_set_and, pys_set_assign, pys_set_isub, pys_set_ixor, pys_set_or,
    pys_set_sub, pys_set_update, pys_set_xor,
)
from runtime_py.dicts import pys_dict_copy, pys_dict_update
from runtime_py.descriptors import vtuple_items
from runtime_py.dynamic import (
    dhi, dkind, dlist, dlo, dname, dnative, dnum, dset, dtype, dval, dwide, dyn_list_extend,
    pys_dyn_int, pys_dyn_ref, pys_dyn_update, pys_rt_dyn_list_at, pys_rt_dyn_list_boxed_slice,
    pys_rt_dyntype_list, pys_rt_dyntype_str, pys_rt_dyntype_tuple,
)
from runtime_py.strs import pys_str_add, pys_str_mul


# ---------- promoting ints (# pystachy: python-int, docs/python-int.md) ----------
# An int of a module that opts in is two words, (lo, hi): hi is null and lo the value where it fits
# in 64 bits; otherwise hi is the value's immutable Mpz, which never fits, and lo is 0. Compiled
# code does 64-bit operands and results inline and calls these for the rest. Every result is
# demoted where it fits, so a value has one representation: values whose hi is null are equal
# where their lo are, and a value with an Mpz never equals one without. An Mpz (mpz/mpz.c, whose
# arithmetic stays C) is its size, the count of its 30-bit digits with the value's sign (zero has
# none), and the digits, the least significant first, in 32-bit slots.


def pys_mpz_binop(a: _rt.Ptr, b: _rt.Ptr, op: int) -> _rt.Ptr: ...
def pys_mpz_unary(a: _rt.Ptr, op: int) -> _rt.Ptr: ...
def pys_mpz_shift(a: _rt.Ptr, count: int, right: int) -> _rt.Ptr: ...
def pys_mpz_pow(a: _rt.Ptr, exponent: int) -> _rt.Ptr: ...
def pys_mpz_bit_length(a: _rt.Ptr) -> int: ...
def pys_mpz_from_int(value: int) -> _rt.Ptr: ...
def pys_mpz_from_str(s: str, base: int) -> _rt.Ptr: ...
def pys_mpz_str(a: _rt.Ptr) -> str: ...
def pys_int_to_bytes(x: int, length: int, order: str, sign: int) -> str: ...
def pys_mpz_to_bytes(a: _rt.Ptr, length: int, order: str, sign: int) -> str: ...
def pys_mpz_from_bytes(b: str, order: str, sign: int) -> _rt.Ptr: ...


@_rt.inline
@_rt.unchecked
def ult(a: int, b: int) -> bool:
    # a < b of two 64-bit patterns as unsigned ints
    return (a ^ (-9223372036854775807 - 1)) < (b ^ (-9223372036854775807 - 1))


@_rt.inline
@_rt.unchecked
def zn(m: _rt.Ptr) -> int:
    # the count of Mpz m's digits
    s = _rt.get(m, "Mpz.size")
    return -s if s < 0 else s


@_rt.inline
@_rt.unchecked
def zdigits(m: _rt.Ptr) -> _rt.Ptr:
    # the address of Mpz m's digits, 30 bits in each 32-bit slot
    return _rt.offset(m, _rt.sizeof("Mpz"))


@_rt.inline
@_rt.unchecked
def zneg(m: _rt.Ptr) -> bool:
    return _rt.get(m, "Mpz.size") < 0


@_rt.inline
@_rt.unchecked
def imul_hi(a: int, b: int) -> int:
    # the high 64 bits of the signed 128-bit product of a and b (wrap_mul gives the low ones)
    return _rt.wrap_sub(_rt.wrap_sub(_rt.mul_hi(a, b), b if a < 0 else 0), a if b < 0 else 0)


@_rt.unchecked
def big_of(m: _rt.Ptr) -> tuple[int, _rt.Ptr]:
    # Mpz m's value, demoted where it fits
    n = zn(m)
    if n < 3 or (n == 3 and _rt.i32_at(zdigits(m), 2) < 16):  # at most 64 bits of magnitude
        u = 0
        i = n
        while i > 0:
            i -= 1
            u = _rt.shl(u, 30) | _rt.i32_at(zdigits(m), i)
        if not zneg(m):
            if u >= 0:  # (u <= INT64_MAX as unsigned)
                return u, _rt.nil()
        elif u >= 0 or u == -9223372036854775807 - 1:  # (u <= 2**63)
            return _rt.wrap_sub(0, u), _rt.nil()
    return 0, m


@_rt.unchecked
def big128(hi: int, lo: int) -> tuple[int, _rt.Ptr]:
    # the exact 128-bit result hi:lo (two's complement) of two 64-bit operands
    if hi == _rt.ashr(lo, 63):
        return lo, _rt.nil()
    negative = hi < 0
    if negative:  # its magnitude
        hi = ~hi if lo != 0 else _rt.wrap_sub(0, hi)
        lo = _rt.wrap_sub(0, lo)
    m = pys_alloc_atomic(_rt.sizeof("Mpz") + 20)  # (2**127 has 128 bits: five 30-bit digits)
    n = 0
    while hi != 0 or lo != 0:
        _rt.put_i32(zdigits(m), n, lo & 1073741823)
        lo = _rt.lshr(lo, 30) | _rt.shl(hi, 34)
        hi = _rt.lshr(hi, 30)
        n += 1
    _rt.set(m, "Mpz.size", -n if negative else n)
    return 0, m


@_rt.unchecked
def big_mpz(lo: int, hi: _rt.Ptr, tmp: _rt.Ptr) -> _rt.Ptr:
    # a value as an Mpz: its own, or one that fits written into tmp, three words of the caller's
    # frame (three 30-bit digits hold 64 bits). The pys_mpz_* functions only read their operands
    # and return fresh values or the shared zero (a shift by 0 returns its operand, which big_of
    # then demotes), so none of tmp outlives the call that made it
    if not _rt.null(hi):
        return hi
    u = _rt.wrap_sub(0, lo) if lo < 0 else lo
    n = 0
    while u != 0:
        _rt.put_i32(zdigits(tmp), n, u & 1073741823)
        u = _rt.lshr(u, 30)
        n += 1
    _rt.set(tmp, "Mpz.size", -n if lo < 0 else n)
    return tmp


@_rt.unchecked
def big_pow64(a: int, b: int) -> tuple[int, int]:
    # a ** b for b >= 0: (1, the power) where it fits in 64 bits, else (0, 0)
    if a == 0 or a == 1:
        return 1, a if b != 0 else 1
    if a == -1:
        return 1, -1 if b & 1 != 0 else 1
    r = 1
    x = a
    while True:  # |a| >= 2: past 63 steps it no longer fits
        if b & 1 != 0:
            if _rt.mul_ovf(r, x):
                return 0, 0
            r = r * x
        b = _rt.lshr(b, 1)
        if b == 0:
            return 1, r
        if _rt.mul_ovf(x, x):
            return 0, 0
        x = x * x
    return 0, 0


@_rt.unchecked
def pys_big_op(alo: int, ahi: _rt.Ptr, blo: int, bhi: _rt.Ptr, op: int) -> tuple[int, _rt.Ptr]:
    # a op b; op is pys_mpz_binop's 0 + 1 - 2 * 3 // 4 % 5 & 6 | 7 ^, or 8 <<, 9 >>, 10 **
    if _rt.null(ahi) and _rt.null(bhi):  # both fit: where the compiled 64-bit step overflowed
        if op == 0:
            r = _rt.wrap_add(alo, blo)
            lo, hi = big128(_rt.ashr(alo, 63) + _rt.ashr(blo, 63) + (1 if ult(r, alo) else 0), r)
            return lo, hi
        if op == 1:
            r = _rt.wrap_sub(alo, blo)
            lo, hi = big128(_rt.ashr(alo, 63) - _rt.ashr(blo, 63) - (1 if ult(alo, blo) else 0), r)
            return lo, hi
        if op == 2:
            lo, hi = big128(imul_hi(alo, blo), _rt.wrap_mul(alo, blo))
            return lo, hi
        if op == 3:
            if blo == -1:  # -a, which past 64 bits is 2**63
                lo, hi = big128(~_rt.ashr(alo, 63) + (1 if alo == 0 else 0), _rt.wrap_sub(0, alo))
                return lo, hi
            return pys_floordiv(alo, blo), _rt.nil()
        if op == 4:
            return pys_mod(alo, blo), _rt.nil()
        if op == 5:
            return alo & blo, _rt.nil()
        if op == 6:
            return alo | blo, _rt.nil()
        if op == 7:
            return alo ^ blo, _rt.nil()
        if op == 8:
            if blo < 0:
                raise ValueError("negative shift count")
            if alo == 0:
                return 0, _rt.nil()
            if blo < 64:
                r = _rt.shl(alo, blo)
                if _rt.ashr(r, blo) == alo:
                    return r, _rt.nil()
        elif op == 9:
            return pys_shr(alo, blo), _rt.nil()
        elif op == 10:
            if blo < 0:
                if alo != 0:
                    raise ValueError("negative exponent for int ** int")
                raise ZeroDivisionError("0.0 cannot be raised to a negative power")
            fits, r = big_pow64(alo, blo)
            if fits != 0:
                return r, _rt.nil()
        else:
            raise ValueError("invalid int operation")
    ta = _rt.words(3)
    tb = _rt.words(3)
    a = big_mpz(alo, ahi, ta)
    if op <= 7:
        lo, hi = big_of(pys_mpz_binop(a, big_mpz(blo, bhi, tb), op))
        return lo, hi
    negative = zneg(bhi) if not _rt.null(bhi) else blo < 0
    if op == 8 or op == 9:
        if negative:
            raise ValueError("negative shift count")
        # a left shift by 2**62 or more of a nonzero value needs more memory than there is:
        # CPython's MemoryError, where pys_mpz_shift's size check would raise OverflowError near 2**63
        if _rt.null(bhi) and (op == 9 or zn(a) == 0 or blo < 4611686018427387904):
            lo, hi = big_of(pys_mpz_shift(a, blo, 1 if op == 9 else 0))
            return lo, hi
        if op == 9 or zn(a) == 0:
            return -1 if op == 9 and zneg(a) else 0, _rt.nil()
        raise MemoryError  # (a count past 64 bits: CPython runs out of memory)
    if op != 10:
        raise ValueError("invalid int operation")
    if negative:
        if zn(a) != 0:
            raise ValueError("negative exponent for int ** int")
        raise ZeroDivisionError("0.0 cannot be raised to a negative power")
    if _rt.null(bhi):
        lo, hi = big_of(pys_mpz_pow(a, blo))
        return lo, hi
    # an exponent past 64 bits: only 0, 1 and -1 have a power that fits in memory
    if _rt.null(ahi) and (alo == 0 or alo == 1):
        return alo, _rt.nil()
    if _rt.null(ahi) and alo == -1:
        return -1 if _rt.i32_at(zdigits(bhi), 0) & 1 != 0 else 1, _rt.nil()
    raise MemoryError


@_rt.unchecked
def pys_big_cmp(alo: int, ahi: _rt.Ptr, blo: int, bhi: _rt.Ptr) -> int:
    # -1, 0 or 1
    if _rt.null(ahi) and _rt.null(bhi):
        return 1 if alo > blo else -1 if alo < blo else 0
    if not _rt.null(ahi) and not _rt.null(bhi):
        return pys_mpz_cmp(ahi, bhi)
    # one Mpz, which never fits: its sign orders it past every 64-bit value
    if not _rt.null(ahi):
        return -1 if zneg(ahi) else 1
    return 1 if zneg(bhi) else -1


@_rt.unchecked
def mpz_of_float(d: float) -> _rt.Ptr:
    # the Mpz of a whole float d, |d| >= 2**63 and finite: its 53-bit significand, shifted
    b = _rt.float_bits(d) & 9223372036854775807
    t = pys_mpz_shift(pys_mpz_from_int((b & 4503599627370495) | 4503599627370496), _rt.lshr(b, 52) - 1075, 0)
    return pys_mpz_unary(t, 0) if d < 0.0 else t


@_rt.unchecked
def pys_big_cmp_float(lo: int, hi: _rt.Ptr, d: float) -> int:
    # exactly, as CPython: -1, 0, 1, or 2 where d is a NaN
    if _rt.null(hi):
        return pys_cmp_if(lo, d)
    b = _rt.float_bits(d) & 9223372036854775807
    if b > 9218868437227405312:  # (a NaN)
        return 2
    if b == 9218868437227405312:  # (an infinity)
        return -1 if d > 0.0 else 1
    if abs(d) < 9223372036854775808.0:  # (hi is past 2**63)
        return -1 if zneg(hi) else 1
    return pys_mpz_cmp(hi, mpz_of_float(d))


def pys_big_str(lo: int, hi: _rt.Ptr) -> str:
    return pys_mpz_str(hi) if not _rt.null(hi) else pys_str_int(lo)


def pys_big_to_bytes(lo: int, hi: _rt.Ptr, length: int, order: str, sign: int) -> str:
    # x.to_bytes(length, order, signed=sign) of a promoting int: runtime.c's, of either form
    return pys_mpz_to_bytes(hi, length, order, sign) if not _rt.null(hi) else pys_int_to_bytes(lo, length, order, sign)


@_rt.unchecked
def pys_big_from_bytes(b: str, order: str, sign: int) -> tuple[int, _rt.Ptr]:
    # int.from_bytes(b, order, signed=sign) in a module whose ints promote: its value, demoted
    # where it fits
    lo, hi = big_of(pys_mpz_from_bytes(b, order, sign))
    return lo, hi


@_rt.unchecked
def pys_big_from_str(s: str, base: int) -> tuple[int, _rt.Ptr]:
    lo, hi = big_of(pys_mpz_from_str(s, base))
    return lo, hi


@_rt.unchecked
def pys_big_from_float(d: float) -> tuple[int, _rt.Ptr]:
    # int(d): truncated toward zero, exactly
    b = _rt.float_bits(d) & 9223372036854775807
    if b > 9218868437227405312:
        raise ValueError("cannot convert float NaN to integer")
    if b == 9218868437227405312:
        raise OverflowError("cannot convert float infinity to integer")
    if d > -9223372036854775808.0 and d < 9223372036854775808.0:
        return _rt.f2i(d), _rt.nil()
    lo, hi = big_of(mpz_of_float(d))
    return lo, hi


@_rt.unchecked
def pys_big_round(d: float) -> tuple[int, _rt.Ptr]:
    # round(d): half to even, exactly. From 2**52 on, d is whole (a NaN fails the test too): int(d)'s
    # value, and its errors
    if abs(d) < 4503599627370496.0:
        return pys_round(d), _rt.nil()
    lo, hi = pys_big_from_float(d)
    return lo, hi


@_rt.unchecked
def pys_big_round_int(lo: int, hi: _rt.Ptr, n: int) -> tuple[int, _rt.Ptr]:
    # round(x, n) of an int: x for n >= 0, else the nearest multiple of 10**-n, ties to the even one
    if n >= 0:
        return lo, hi
    if _rt.null(hi) and n >= -18:  # 10**18 < 2**63: q * m in 128 bits
        m = 1
        k = n
        while k != 0:
            m = m * 10
            k += 1
        q = _rt.sdiv(lo, m)
        r = _rt.srem(lo, m)
        if r < 0:  # lo = q * m + r, 0 <= r < m
            r += m
            q -= 1
        if 2 * r > m or (2 * r == m and q & 1 != 0):
            q += 1
        rlo, rhi = big128(imul_hi(q, m), _rt.wrap_mul(q, m))
        return rlo, rhi
    t = _rt.words(3)
    x = big_mpz(lo, hi, t)
    # |x| < 2**b for b bits, and 10**k >= 2**(b + 1) for k > b: there x rounds to 0, without
    # computing 10**k, which past b bits could exhaust memory (CPython computes it)
    if n < -pys_mpz_bit_length(x):
        return 0, _rt.nil()
    p = pys_mpz_pow(pys_mpz_from_int(10), -n)
    pq = pys_mpz_binop(x, p, 3)  # floor division: 0 <= pr < p
    pr = pys_mpz_binop(x, p, 4)
    c = pys_mpz_cmp(pys_mpz_shift(pr, 1, 0), p)
    if c > 0 or (c == 0 and zn(pq) != 0 and _rt.i32_at(zdigits(pq), 0) & 1 != 0):
        pq = pys_mpz_binop(pq, pys_mpz_from_int(1), 0)
    rlo, rhi = big_of(pys_mpz_binop(pq, p, 2))
    return rlo, rhi


@_rt.unchecked
def pys_big_hash(lo: int, hi: _rt.Ptr) -> int:
    # CPython's: the magnitude modulo 2**61 - 1, then the sign. Its high bits are worth 1 each
    # (2**61 is 1 modulo 2**61 - 1), so one subtraction reduces their sum
    if not _rt.null(hi):
        return pys_mpz_hash(hi)
    u = _rt.wrap_sub(0, lo) if lo < 0 else lo
    m = (u & 2305843009213693951) + _rt.lshr(u, 61)
    if m >= 2305843009213693951:
        m -= 2305843009213693951
    r = -m if lo < 0 else m
    return -2 if r == -1 else r


@_rt.unchecked
def pys_big_bit_length(lo: int, hi: _rt.Ptr) -> int:
    return pys_mpz_bit_length(hi) if not _rt.null(hi) else pys_int_bit_length(lo)


@_rt.unchecked
def pys_big_bit_count(lo: int, hi: _rt.Ptr) -> int:
    # the ones of |x|
    if _rt.null(hi):
        return pys_int_bit_count(lo)
    c = 0
    for i in range(zn(hi)):
        c += _rt.ctpop(_rt.i32_at(zdigits(hi), i))
    return c


def pys_big_format(lo: int, hi: _rt.Ptr, spec: str) -> str:
    # format(x, spec), as CPython formats an int
    if _rt.null(hi):
        return pys_format_int(lo, 0, spec)
    # the type is the spec's last character, where it is a letter or %: a fill character is
    # followed by its alignment
    t = _rt.byte(spec, len(spec) - 1) if len(spec) != 0 else 0
    if t == ord("e") or t == ord("E") or t == ord("f") or t == ord("F") or t == ord("g") or t == ord("G") or t == ord("%"):
        return pys_format_float(pys_big_float(lo, hi), spec)
    if t == ord("c"):
        raise OverflowError("Python int too large to convert to C long")  # (CPython's, for a code past 64 bits)
    bits = 1 if t == ord("b") else 3 if t == ord("o") else 4 if t == ord("x") or t == ord("X") else 0
    if bits == 0:
        digits = pys_mpz_str(pys_mpz_unary(hi, 1))  # (CPython's 4300-digit limit applies)
    else:  # |x| in base 2, 8 or 16, from its bits
        nd = (pys_mpz_bit_length(hi) + bits - 1) // bits
        s = _rt.str_new(nd)
        for k in range(nd):  # digit k from the least significant
            v = 0
            j = bits
            while j > 0:
                j -= 1
                bit = k * bits + j
                w = bit // 30
                v = v << 1 | ((_rt.i32_at(zdigits(hi), w) >> bit % 30) & 1 if w < zn(hi) else 0)
            _rt.str_put(s, nd - 1 - k, 48 + v if v < 10 else (55 if t == ord("X") else 87) + v)
        digits = _rt.str_done(s)
    return pys_format_bigdigits(1 if zneg(hi) else 0, digits, spec)


@_rt.unchecked
def pys_big_powmod(alo: int, ahi: _rt.Ptr, blo: int, bhi: _rt.Ptr, mlo: int, mhi: _rt.Ptr) -> tuple[int, _rt.Ptr]:
    # pow(a, b, m), as CPython's long_pow
    if _rt.null(ahi) and _rt.null(bhi) and _rt.null(mhi):
        return pys_powmod(alo, blo, mlo), _rt.nil()
    ta = _rt.words(3)
    tb = _rt.words(3)
    tm = _rt.words(3)
    a = big_mpz(alo, ahi, ta)
    b = big_mpz(blo, bhi, tb)
    m = big_mpz(mlo, mhi, tm)
    if zn(m) == 0:
        raise ValueError("pow() 3rd argument cannot be 0")
    n = pys_mpz_unary(m, 1)  # n = |m|
    x = a
    if zn(n) == 1 and _rt.i32_at(zdigits(n), 0) == 1:
        return 0, _rt.nil()
    if zneg(b):  # a negative exponent: the power of a's inverse modulo n
        p = x  # (long_invmod: Euclid)
        q = n
        s = pys_mpz_from_int(1)
        t = pys_mpz_from_int(0)
        while zn(q) != 0:
            d = pys_mpz_binop(p, q, 3)
            u = pys_mpz_binop(p, pys_mpz_binop(d, q, 2), 1)
            w = pys_mpz_binop(s, pys_mpz_binop(d, t, 2), 1)
            p = q
            q = u
            s = t
            t = w
        if zn(p) != 1 or zneg(p) or _rt.i32_at(zdigits(p), 0) != 1:
            raise ValueError("base is not invertible for the given modulus")
        x = s
        b = pys_mpz_unary(b, 1)
    x = pys_mpz_binop(x, n, 4)  # 0 <= x < n
    r = pys_mpz_from_int(1)
    i = pys_mpz_bit_length(b)
    while i != 0:  # left to right: square, then multiply where the bit is set
        r = pys_mpz_binop(pys_mpz_binop(r, r, 2), n, 4)
        if _rt.lshr(_rt.i32_at(zdigits(b), _rt.udiv(i - 1, 30)), _rt.urem(i - 1, 30)) & 1 != 0:
            r = pys_mpz_binop(pys_mpz_binop(r, x, 2), n, 4)
        i -= 1
    if zneg(m) and zn(r) != 0:  # the result has the sign of m
        r = pys_mpz_binop(r, n, 1)
    lo, hi = big_of(r)
    return lo, hi


@_rt.unchecked
def pys_big_sum(l: _rt.Ptr, slo: int, shi: _rt.Ptr) -> tuple[int, _rt.Ptr]:
    # sum(l, start) of a list of ints: past 64 bits, exactly
    i = 0
    big = not _rt.null(_rt.getp(l, "List.ids"))
    if _rt.null(shi):  # 64-bit additions until one overflows or an item is past 64 bits
        s = slo
        while i < _rt.get(l, "List.len"):
            v = _rt.word(_rt.getp(l, "List.a"), i)
            if big and not _rt.null(pys_rt_lbig(l, i)):
                break
            t = _rt.wrap_add(s, v)
            if (s ^ t) & (v ^ t) < 0:
                break
            s = t
            i += 1
        if i == _rt.get(l, "List.len"):
            return s, _rt.nil()
        slo = s
    alo = slo
    ahi = shi
    while i < _rt.get(l, "List.len"):
        m = pys_rt_lbig(l, i)
        alo, ahi = pys_big_op(alo, ahi, 0 if not _rt.null(m) else _rt.word(_rt.getp(l, "List.a"), i), m, 0)
        i += 1
    return alo, ahi


@_rt.inline
@_rt.unchecked
def pow2(e: int) -> float:
    # 2**e, for -1022 <= e <= 1023
    return _rt.bits_float(_rt.shl(e + 1023, 52))


@_rt.unchecked
def scale2(x: float, e: int) -> float:
    # ldexp(x, e) of a float x below 2**64, for |e| < 2000: by powers of two, each product exact
    # while it is normal, as the results here are where they are not infinite
    if e < -1000:
        x = x * pow2(-1000)
        e += 1000
    elif e > 1000:
        x = x * pow2(1000)
        e -= 1000
    return x * pow2(e)


@_rt.inline
@_rt.unchecked
def u2f(u: int) -> float:
    # a 64-bit pattern as an unsigned int, converted to a float (rounded once: the bit shifted
    # away sticks to the one below)
    return float(u) if u >= 0 else float(_rt.lshr(u, 1) | (u & 1)) * 2.0


@_rt.unchecked
def pys_big_truediv(alo: int, ahi: _rt.Ptr, blo: int, bhi: _rt.Ptr) -> float:
    # a / b, rounded once: CPython 3.13.16's long_true_divide (Objects/longobject.c), whose steps and
    # rounding of the low digit this follows on the Mpz core, used under the Python Software
    # Foundation License Version 2 (THIRD_PARTY_NOTICES)
    if _rt.null(ahi) and _rt.null(bhi):
        return pys_idiv(alo, blo)
    ta = _rt.words(3)
    tb = _rt.words(3)
    a = big_mpz(alo, ahi, ta)
    b = big_mpz(blo, bhi, tb)
    if zn(b) == 0:
        raise ZeroDivisionError("division by zero")
    zero = _rt.bits_float(-9223372036854775807 - 1) if zneg(a) != zneg(b) else 0.0
    if zn(a) == 0:
        return zero
    # x = |a| * 2**-shift, with shift chosen so that x // |b| has DBL_MANT_DIG + 2 or 3 bits (or
    # fewer, for a subnormal result); the bits shifted or divided away make the sticky bit
    diff = pys_mpz_bit_length(a) - pys_mpz_bit_length(b)
    if diff > 1024:  # (DBL_MAX_EXP)
        raise OverflowError("integer division result too large for a float")
    if diff < -1021 - 53 - 1:  # (DBL_MIN_EXP - DBL_MANT_DIG - 1)
        return zero
    shift = (diff if diff > -1021 else -1021) - 53 - 2
    m = pys_mpz_unary(a, 1)  # |a|: fresh
    inexact = 0
    if shift <= 0:
        x = pys_mpz_shift(m, -shift, 0)
    else:
        x = pys_mpz_shift(m, shift, 1)
        inexact = 1 if pys_mpz_cmp(pys_mpz_shift(x, shift, 0), m) != 0 else 0
    d = pys_mpz_unary(b, 1)
    q = pys_mpz_binop(x, d, 3)  # a fresh quotient, never 0
    if zn(pys_mpz_binop(x, d, 4)) != 0:
        inexact = 1
    qbits = pys_mpz_bit_length(q)
    extra = (qbits if qbits > -1021 - shift else -1021 - shift) - 53  # 2 or 3
    mask = _rt.shl(1, extra - 1)
    low = _rt.i32_at(zdigits(q), 0) | inexact
    if low & mask != 0 and low & (3 * mask - 1) != 0:  # round half to even (a carry stays in the digit)
        low += mask
    _rt.put_i32(zdigits(q), 0, low & ~(2 * mask - 1))
    dq = 0.0  # exact: at most 54 bits
    i = zn(q)
    while i != 0:
        dq = dq * 1073741824.0 + float(_rt.i32_at(zdigits(q), i - 1))
        i -= 1
    if shift + qbits >= 1024 and (shift + qbits > 1024 or dq == pow2(qbits)):
        raise OverflowError("integer division result too large for a float")
    r = scale2(dq, shift)
    return -r if zneg(a) != zneg(b) else r


@_rt.unchecked
def pys_big_float(lo: int, hi: _rt.Ptr) -> float:
    # rounded once, to nearest even, as CPython's int.__float__
    if _rt.null(hi):
        return float(lo)
    bits = pys_mpz_bit_length(hi)
    if bits > 1024:
        raise OverflowError("int too large to convert to float")
    r = scale2(big_frac(hi, bits), bits)
    if _rt.float_bits(r) & 9223372036854775807 == 9218868437227405312:
        raise OverflowError("int too large to convert to float")
    return -r if zneg(hi) else r


@_rt.unchecked
def big_frac(hi: _rt.Ptr, bits: int) -> float:
    # the magnitude of Mpz hi, of bits bits, as m * 2**bits: m rounded once, to nearest even, in
    # [0.5, 1], 1 where the rounding carries into the next power of two
    n = zn(hi)
    k = n if n < 3 else 3
    # the top digits, at most 90 bits (thi:tlo), then 64 of them with a sticky bit for the rest
    thi = 0
    tlo = 0
    i = n
    while i > n - k:
        thi = _rt.shl(thi, 30) | _rt.lshr(tlo, 34)
        tlo = _rt.shl(tlo, 30) | _rt.i32_at(zdigits(hi), i - 1)
        i -= 1
    sticky = 0
    i = n - k
    while i != 0 and sticky == 0:
        sticky = 1 if _rt.i32_at(zdigits(hi), i - 1) != 0 else 0
        i -= 1
    e = (n - k) * 30
    tb = bits - e
    s = tb - 64 if tb > 64 else 0
    if s != 0:
        sticky |= 1 if tlo & (_rt.shl(1, s) - 1) != 0 else 0
        tlo = _rt.lshr(tlo, s) | _rt.shl(thi, 64 - s)
        e += s
    return scale2(u2f(tlo | sticky), e - bits)  # 64 bits: the sticky bit is below the rounding


def pys_m_log(x: float) -> float: ...
def pys_m_log2(x: float) -> float: ...
def pys_m_log10(x: float) -> float: ...


def log_kind(x: float, kind: int) -> float:
    # math.log (kind 0), log2 (1) or log10 (2) of x, with CPython's domain checks (runtime.c)
    if kind == 1:
        return pys_m_log2(x)
    if kind == 2:
        return pys_m_log10(x)
    return pys_m_log(x)


@_rt.unchecked
def pys_big_log(lo: int, hi: _rt.Ptr, kind: int) -> float:
    # math.log (kind 0), log2 (1) or log10 (2) of a promoting int, as CPython's loghelper takes an
    # int: ValueError where it is not positive; else the logarithm of the int as a
    # float, rounded once, or where that float would overflow, of its fraction m and its exponent
    # e (the int is about m * 2**e, 0.5 <= m < 1): log(m) + log(2) * e
    if _rt.null(hi):
        if lo <= 0:
            raise ValueError("math domain error")
        return log_kind(float(lo), kind)
    if zneg(hi):
        raise ValueError("math domain error")
    e = pys_mpz_bit_length(hi)
    m = big_frac(hi, e)
    if m == 1.0:
        m = 0.5
        e += 1
    if e <= 1024:
        return log_kind(scale2(m, e), kind)
    return log_kind(m, kind) + log_kind(2.0, kind) * float(e)


# ---------- dynamic values: arithmetic ----------
# a OP b of Any's boxes, op 0..11 = + - * / // % ** << >> & | ^ and 12 divmod() (the program runs a
# class's dunders first), a OP= b, the unary operators - + ~ abs() (op 0..3) and round(). Where an
# operand is a promoting int (an int past 64 bits, or any int in a module that promotes them),
# dyn_big_* compute the result with the promoting ints' functions above.


def pys_dyn_float(x: float) -> _rt.Ptr: ...
def pys_rt_dyntype_dict() -> _rt.Ptr: ...
def pys_rt_dyn_bool(b: int) -> _rt.Ptr: ...
def pys_fpow(a: float, b: float) -> float: ...
def pys_ffloordiv(a: float, b: float) -> float: ...
def pys_fmod(a: float, b: float) -> float: ...
def pys_round_n(x: float, n: int) -> float: ...


@_rt.inline
def int_mod_keeps(x: int, m: int) -> bool:
    # does CPython's x % m, as divmod(x, m)'s remainder too, give the exact int x itself, for x and
    # m of 64 bits: long_rem returns x where |x| has fewer 30-bit digits than |m|, or as many and a
    # smaller top digit, but for two one-digit operands (fast_mod), and l_mod then adds m to a
    # remainder of the other sign. That is |x| below |m| with its low 30 bits cleared (60 where
    # |m| has three digits) and x of m's sign: compared unsigned, an x of the other sign is no
    # such magnitude (an x of 0 is the small int 0 either way)
    ux = _rt.wrap_sub(0, x) if m < 0 else x
    um = _rt.wrap_sub(0, m) if m < 0 else m
    low = -1152921504606846976 if _rt.ult(1152921504606846975, um) else -1073741824
    return _rt.ult(ux, um & low)


@_rt.unchecked
def big_digit(lo: int, hi: _rt.Ptr, i: int) -> int:
    # 30-bit digit i of |v|, for promoting int v (lo, hi) as CPython stores it (an Mpz's digits are
    # CPython's): 0 past the last
    if not _rt.null(hi):
        return _rt.i32_at(zdigits(hi), i) if i < zn(hi) else 0
    u = _rt.wrap_sub(0, lo) if lo < 0 else lo
    return _rt.lshr(u, 30 * i) & 1073741823 if i < 3 else 0


@_rt.unchecked
def big_digits(lo: int, hi: _rt.Ptr) -> int:
    # the count of |v|'s 30-bit digits, for promoting int v (lo, hi)
    if not _rt.null(hi):
        return zn(hi)
    n = 3
    while n > 0 and big_digit(lo, hi, n - 1) == 0:
        n -= 1
    return n


@_rt.unchecked
def pys_big_mod_keeps(xlo: int, xhi: _rt.Ptr, mlo: int, mhi: _rt.Ptr) -> int:
    # int_mod_keeps of promoting ints x and m (1 or 0), by the digits long_rem compares; an operand
    # past 64 bits has three digits or more, so no two such operands are both one digit long
    if _rt.null(xhi) and _rt.null(mhi):
        return 1 if int_mod_keeps(xlo, mlo) else 0
    xneg = zneg(xhi) if not _rt.null(xhi) else xlo < 0
    mneg = zneg(mhi) if not _rt.null(mhi) else mlo < 0
    if xneg != mneg:
        return 0
    dx = big_digits(xlo, xhi)
    dm = big_digits(mlo, mhi)
    if dx != dm:
        return 1 if dx < dm else 0
    return 1 if big_digit(xlo, xhi, dm - 1) < big_digit(mlo, mhi, dm - 1) else 0


@_rt.unchecked
def dyn_big_binop(a: _rt.Ptr, b: _rt.Ptr, op: int) -> _rt.Ptr:
    # a OP b of two ints or bools, op 0..12 as pys_dyn_binop's
    xlo = dlo(a)
    xhi = dhi(a)
    ylo = dlo(b)
    yhi = dhi(b)
    if op == 12:  # (x // y first: its ZeroDivisionError is divmod()'s)
        qlo, qhi = pys_big_op(xlo, xhi, ylo, yhi, 3)
        q = pys_dyn_big(qlo, qhi)
        rlo, rhi = pys_big_op(xlo, xhi, ylo, yhi, 4)
        return dyn_pair(q, pys_dyn_big(rlo, rhi))
    if op == 3:
        return pys_dyn_float(pys_big_truediv(xlo, xhi, ylo, yhi))
    if op == 6 and (zneg(yhi) if not _rt.null(yhi) else ylo < 0):
        return pys_dyn_float(pys_fpow(pys_big_float(xlo, xhi), pys_big_float(ylo, yhi)))
    if op >= 9 and dkind(a) == 1 and dkind(b) == 1:  # (bool's bitwise operators return bool, in a promoting module too)
        return pys_rt_dyn_bool(dval(a) & dval(b) if op == 9 else dval(a) | dval(b) if op == 10 else dval(a) ^ dval(b))
    k = op if op <= 2 else 3 if op == 4 else 4 if op == 5 else 10 if op == 6 else 8 if op == 7 else 9 if op == 8 else op - 4
    lo, hi = pys_big_op(xlo, xhi, ylo, yhi, k)
    return pys_dyn_big(lo, hi)


@_rt.unchecked
def dyn_big_unary(a: _rt.Ptr, op: int) -> _rt.Ptr:
    # op 0..3 (- + ~ abs) of an int or a bool
    xlo = dlo(a)
    xhi = dhi(a)
    if op == 1 and dkind(a) == 2:
        return a
    if op == 3 and not (zneg(xhi) if not _rt.null(xhi) else xlo < 0):
        return a if dkind(a) == 2 else pys_dyn_int(xlo)
    if op == 0 or op == 3:
        lo, hi = pys_big_op(0, _rt.nil(), xlo, xhi, 1)
        return pys_dyn_big(lo, hi)
    if op == 2:
        lo, hi = pys_big_op(xlo, xhi, -1, _rt.nil(), 7)
        return pys_dyn_big(lo, hi)
    return pys_dyn_int(xlo)  # (+bool is int)


@_rt.unchecked
def dyn_big_round(a: _rt.Ptr, nd: int) -> _rt.Ptr:
    # round(x, nd) of an int x, for nd < 0: the nearest multiple of m = 10**-nd, a tie to the even
    # multiple, as CPython's _PyLong_DivmodNear gives it; 0 where |x| < m / 2, without making m
    xlo = dlo(a)
    xhi = dhi(a)
    if nd < -pys_big_bit_length(xlo, xhi):
        return pys_dyn_int(0)
    mlo, mhi = pys_big_op(10, _rt.nil(), -nd, _rt.nil(), 10)
    qlo, qhi = pys_big_op(xlo, xhi, mlo, mhi, 3)
    rlo, rhi = pys_big_op(xlo, xhi, mlo, mhi, 4)  # (0 <= r < m)
    tlo, thi = pys_big_op(rlo, rhi, 2, _rt.nil(), 2)
    c = pys_big_cmp(tlo, thi, mlo, mhi)
    odd = 0
    if c == 0:
        odd, ohi = pys_big_op(qlo, qhi, 1, _rt.nil(), 5)
    if c > 0 or odd != 0:
        qlo, qhi = pys_big_op(qlo, qhi, 1, _rt.nil(), 0)
    lo, hi = pys_big_op(qlo, qhi, mlo, mhi, 2)
    return pys_dyn_big(lo, hi)


@_rt.inline
@_rt.unchecked
def dseq(x: _rt.Ptr) -> bool:
    # a str, list or tuple
    k = dkind(x)
    return k == 4 or k == 5 or k == 7


@_rt.inline
@_rt.unchecked
def dfloat(x: _rt.Ptr) -> float:
    # a number's value as a float: a float's own, an int's or a bool's converted
    return _rt.bits_float(dval(x)) if dkind(x) == 3 else pys_big_float(dlo(x), dhi(x))


@_rt.unchecked
def dyn_pair(x: _rt.Ptr, y: _rt.Ptr) -> _rt.Ptr:
    # the tuple (x, y), as divmod() returns its quotient and remainder
    t = pys_alloc(_rt.sizeof("VTuple") + 16)
    _rt.set(t, "VTuple.len", 2)
    _rt.put(vtuple_items(t), 0, _rt.addr(x))
    _rt.put(vtuple_items(t), 1, _rt.addr(y))
    return pys_dyn_ref(pys_rt_dyntype_tuple(), t)


@_rt.unchecked
def dop_name(op: int) -> str:
    if op == 0:
        return "+"
    if op == 1:
        return "-"
    if op == 2:
        return "*"
    if op == 3:
        return "/"
    if op == 4:
        return "//"
    if op == 5:
        return "%"
    if op == 6:
        return "**"
    if op == 7:
        return "<<"
    if op == 8:
        return ">>"
    if op == 9:
        return "&"
    if op == 10:
        return "|"
    if op == 11:
        return "^"
    return "divmod()"


@_rt.cold
@_rt.unchecked
def dyn_unsupported(a: _rt.Ptr, b: _rt.Ptr, op: int, inplace: int) -> _rt.Ptr:
    # (CPython's text names an in-place operator by its own symbol, **= too, and ** as "** or pow()")
    raise TypeError("unsupported operand type(s) for " + dop_name(op) + ("=" if inplace != 0 else " or pow()" if op == 6 else "") + ": '" + dname(a) + "' and '" + dname(b) + "'")


@_rt.cold
@_rt.unchecked
def dyn_not_int(n: _rt.Ptr) -> _rt.Ptr:
    raise TypeError("can't multiply sequence by non-int of type '" + dname(n) + "'")


@_rt.unchecked
def dyn_repeat(seq: _rt.Ptr, n: _rt.Ptr) -> _rt.Ptr:
    # seq * n, for a str, list or tuple and an int (or bool)
    if dwide(n):
        raise OverflowError("cannot fit 'int' into an index-sized integer")
    k = 0 if dval(n) < 0 else dval(n)
    ks = dkind(seq)
    if ks == 4:
        return pys_dyn_ref(pys_rt_dyntype_str(), _rt.ref(pys_str_mul(_rt.as_str(dlist(seq)), k)))
    if ks == 5:
        if not dnative(seq):
            return pys_dyn_ref(pys_rt_dyntype_list(), pys_list_mul(dlist(seq), k))
        nitems = _rt.get(dlist(seq), "List.len")
        if k == 0 or nitems == 0:
            return pys_dyn_ref(pys_rt_dyntype_list(), pys_list_new(0))
        if nitems > _rt.udiv(576460752303423487, k):  # (INT64_MAX >> 4)
            raise MemoryError
        r = pys_rt_dyn_list_boxed_slice(seq, -9223372036854775807 - 1, -9223372036854775807 - 1, 1)
        pys_list_imul(r, k)
        return pys_dyn_ref(pys_rt_dyntype_list(), r)
    t = dlist(seq)
    nt = _rt.get(t, "VTuple.len")
    if k == 1 or nt == 0:
        return seq  # (CPython's tuple * 1 is the tuple itself)
    if k == 0:
        return pys_dyn_ref(pys_rt_dyntype_tuple(), pys_alloc(_rt.sizeof("VTuple")))  # (the empty tuple)
    if nt > _rt.udiv(_rt.udiv(9223372036854775807 - _rt.sizeof("VTuple"), 8), k):  # (its size in bytes fits)
        raise MemoryError
    r = pys_alloc(_rt.sizeof("VTuple") + nt * k * 8)
    _rt.set(r, "VTuple.len", nt * k)
    for i in range(k):
        _rt.cpy(_rt.at(vtuple_items(r), i * nt), vtuple_items(t), nt * 8)
    return pys_dyn_ref(pys_rt_dyntype_tuple(), r)


def dyn_intop(x: int, y: int, op: int, bools: bool) -> _rt.Ptr:
    # x OP y of two ints or bools within 64 bits (checked: a result past them raises OverflowError)
    if op == 0:
        return pys_dyn_int(x + y)
    if op == 1:
        return pys_dyn_int(x - y)
    if op == 2:
        return pys_dyn_int(x * y)
    if op == 3:
        return pys_dyn_float(pys_idiv(x, y))
    if op == 4:
        return pys_dyn_int(pys_floordiv(x, y))
    if op == 5:
        return pys_dyn_int(pys_mod(x, y))
    if op == 6:
        if y < 0:
            return pys_dyn_float(pys_fpow(float(x), float(y)))  # (2 ** -1 is 0.5)
        return pys_dyn_int(pys_pow(x, y))
    if op == 7:
        return pys_dyn_int(pys_shl(x, y))
    if op == 8:
        return pys_dyn_int(pys_shr(x, y))
    if op <= 11:
        r = x & y if op == 9 else x | y if op == 10 else x ^ y
        return pys_rt_dyn_bool(r) if bools else pys_dyn_int(r)  # (True & False is a bool)
    q = pys_dyn_int(pys_floordiv(x, y))
    return dyn_pair(q, pys_dyn_int(pys_mod(x, y)))


@_rt.unchecked
def dyn_floatop(x: float, y: float, op: int) -> _rt.Ptr:
    # x OP y where an operand is a float, for op 0..6 and 12
    if op == 0:
        return pys_dyn_float(x + y)
    if op == 1:
        return pys_dyn_float(x - y)
    if op == 2:
        return pys_dyn_float(x * y)
    if op == 3:
        return pys_dyn_float(pys_fdiv(x, y))
    if op == 4:
        return pys_dyn_float(pys_ffloordiv(x, y))
    if op == 5:
        return pys_dyn_float(pys_fmod(x, y))
    if op == 6:
        return pys_dyn_float(pys_fpow(x, y))
    if y == 0.0:  # (CPython's float_divmod, whose quotient and remainder // and % give)
        raise ZeroDivisionError("float divmod()")
    q = pys_dyn_float(pys_ffloordiv(x, y))
    return dyn_pair(q, pys_dyn_float(pys_fmod(x, y)))


@_rt.unchecked
def dyn_concat(a: _rt.Ptr, b: _rt.Ptr) -> _rt.Ptr:
    # a + b of two strs, lists or tuples of one kind
    ka = dkind(a)
    if ka == 4:
        return pys_dyn_ref(pys_rt_dyntype_str(), _rt.ref(pys_str_add(_rt.as_str(dlist(a)), _rt.as_str(dlist(b)))))
    if ka == 5:
        if not dnative(a) and not dnative(b):
            return pys_dyn_ref(pys_rt_dyntype_list(), pys_list_add(dlist(a), dlist(b)))
        na = _rt.get(dlist(a), "List.len")
        nb = _rt.get(dlist(b), "List.len")
        if na > 1152921504606846975 - nb:  # (INT64_MAX / 8)
            raise MemoryError
        r = pys_list_new(na + nb)
        for i in range(na):
            pys_list_append(r, _rt.addr(pys_rt_dyn_list_at(a, i)))
        for i in range(nb):
            pys_list_append(r, _rt.addr(pys_rt_dyn_list_at(b, i)))
        return pys_dyn_ref(pys_rt_dyntype_list(), r)
    x = dlist(a)
    y = dlist(b)
    nx = _rt.get(x, "VTuple.len")
    ny = _rt.get(y, "VTuple.len")
    if ny == 0:
        return a
    if nx == 0:
        return b
    t = pys_alloc(_rt.sizeof("VTuple") + (nx + ny) * 8)
    _rt.set(t, "VTuple.len", nx + ny)
    _rt.cpy(vtuple_items(t), vtuple_items(x), nx * 8)
    _rt.cpy(_rt.at(vtuple_items(t), nx), vtuple_items(y), ny * 8)
    return pys_dyn_ref(pys_rt_dyntype_tuple(), t)


@_rt.unchecked
def dyn_binop(a: _rt.Ptr, b: _rt.Ptr, op: int, inplace: int, promote: int) -> _rt.Ptr:
    # a OP b, or a's in-place fallback (inplace)
    ka = dkind(a)
    kb = dkind(b)
    if dnum(a) and dnum(b):
        if (op == 5 or op == 12) and ka == 2 and pys_big_mod_keeps(dlo(a), dhi(a), dlo(b), dhi(b)) != 0:
            # (an exact int that CPython's remainder keeps: a itself, after a quotient of 0)
            return a if op == 5 else dyn_pair(pys_dyn_int(0), a)
        if promote != 0 or dwide(a) or dwide(b):
            return dyn_big_binop(a, b, op)
        return dyn_intop(dval(a), dval(b), op, ka == 1 and kb == 1)
    if (ka == 3 or dnum(a)) and (kb == 3 or dnum(b)) and (op <= 6 or op == 12):
        x = dfloat(a)
        return dyn_floatop(x, dfloat(b), op)
    if op == 0 and dseq(a):
        if ka != kb:
            raise TypeError("can only concatenate " + dname(a) + ' (not "' + dname(b) + '") to ' + dname(a))
        return dyn_concat(a, b)
    if dset(a) and dset(b) and (op == 1 or 9 <= op <= 11):
        # s - t, s & t, s | t and s ^ t of sets and frozensets: a new one of the left operand's
        # type, as set_sub, set_and, set_or and set_xor make it (the typed operators' functions;
        # divmod() of them is unsupported)
        sa = dlist(a)
        sb = dlist(b)
        if op == 1:
            return pys_dyn_ref(dtype(a), pys_set_sub(sa, sb))
        if op == 9:
            return pys_dyn_ref(dtype(a), pys_set_and(sa, sb))
        if op == 10:
            return pys_dyn_ref(dtype(a), pys_set_or(sa, sb))
        return pys_dyn_ref(dtype(a), pys_set_xor(sa, sb))
    if op == 10 and ka == 6 and kb == 6:
        # d | e: a new dict of d's items updated with e's, as dict.__or__
        r = pys_dict_copy(dlist(a))
        pys_dict_update(r, dlist(b))
        return pys_dyn_ref(pys_rt_dyntype_dict(), r)
    if inplace != 0 and op == 2 and (ka == 6 or ka == 8 or ka == 13 or ka == 14):
        # (CPython's *= repeats a sequence on the right only where the left operand's type has no
        # sequence methods: a dict's, a set's, a frozenset's and an object's have them, though no
        # repeat)
        return dyn_unsupported(a, b, op, inplace)
    if op == 2 and (dseq(a) or dseq(b)):
        if dseq(a):
            if not dnum(b):
                return dyn_not_int(b)
            return dyn_repeat(a, b)
        if not dnum(a):
            return dyn_not_int(a)
        return dyn_repeat(b, a)
    return dyn_unsupported(a, b, op, inplace)


def pys_dyn_binop(a: _rt.Ptr, b: _rt.Ptr, op: int) -> _rt.Ptr:
    return dyn_binop(a, b, op, 0, 0)


def pys_dyn_binop_promote(a: _rt.Ptr, b: _rt.Ptr, op: int) -> _rt.Ptr:
    return dyn_binop(a, b, op, 0, 1)


@_rt.unchecked
def dyn_inplace(a: _rt.Ptr, b: _rt.Ptr, op: int, promote: int) -> _rt.Ptr:
    # a OP= b: a list extends or repeats itself in place, as list's __iadd__ and __imul__ do, a
    # dict updates itself, as dict's __ior__ does (dict.update(b): a mapping, or pairs), and a set
    # by another set or frozenset, as set's __ior__, __iand__, __isub__ and __ixor__ do (a
    # frozenset has none of these); other values have no in-place operation and make a new value
    ka = dkind(a)
    if ka == 6 and op == 10:
        pys_dyn_update(dlist(a), b)
        return a
    if ka == 13 and dset(b) and (op == 1 or 9 <= op <= 11):
        s = dlist(a)
        o = dlist(b)
        if op == 10:
            pys_set_update(s, o)
        elif op == 9:
            pys_set_assign(s, pys_set_and(s, o))  # (s takes the intersection's table, set_swap_bodies)
        elif op == 1:
            pys_set_isub(s, o)
        else:
            pys_set_ixor(s, o)
        return a
    if ka == 5 and op == 0:
        dyn_list_extend(a, b)
        return a
    if ka == 5 and op == 2:
        if not dnum(b):
            return dyn_not_int(b)
        if dwide(b):
            raise OverflowError("cannot fit 'int' into an index-sized integer")
        pys_list_imul(dlist(a), 0 if dval(b) < 0 else dval(b))
        return a
    return dyn_binop(a, b, op, 1, promote)


def pys_dyn_inplace(a: _rt.Ptr, b: _rt.Ptr, op: int) -> _rt.Ptr:
    return dyn_inplace(a, b, op, 0)


def pys_dyn_inplace_promote(a: _rt.Ptr, b: _rt.Ptr, op: int) -> _rt.Ptr:
    return dyn_inplace(a, b, op, 1)


@_rt.unchecked
def dyn_unary(a: _rt.Ptr, op: int, promote: int) -> _rt.Ptr:
    # op 0..3: - + ~ abs
    k = dkind(a)
    if dnum(a) and (promote != 0 or dwide(a)):
        return dyn_big_unary(a, op)
    if op == 3:
        if dnum(a):
            v = dval(a)
            if v == -9223372036854775807 - 1:
                raise OverflowError("integer result does not fit in 64 bits")
            # CPython keeps a nonnegative exact int's identity; bool's result is an int
            return a if k == 2 and v >= 0 else pys_dyn_int(-v if v < 0 else v)
        if k == 3:
            return pys_dyn_float(abs(_rt.bits_float(dval(a))))
        raise TypeError("bad operand type for abs(): '" + dname(a) + "'")
    if dnum(a):
        v = dval(a)
        if op == 0:
            if v == -9223372036854775807 - 1:
                raise OverflowError("integer result does not fit in 64 bits")
            return pys_dyn_int(-v)
        return pys_dyn_int(v if op == 1 else ~v)  # (+True is 1)
    if k == 3 and op < 2:
        return a if op == 1 else pys_dyn_float(-_rt.bits_float(dval(a)))
    raise TypeError("bad operand type for unary " + ("-" if op == 0 else "+" if op == 1 else "~") + ": '" + dname(a) + "'")


def pys_dyn_unary(a: _rt.Ptr, op: int) -> _rt.Ptr:
    return dyn_unary(a, op, 0)


def pys_dyn_unary_promote(a: _rt.Ptr, op: int) -> _rt.Ptr:
    return dyn_unary(a, op, 1)


@_rt.unchecked
def dyn_round(x: _rt.Ptr, n: _rt.Ptr, promote: int) -> _rt.Ptr:
    # round(x) (n null) and round(x, n) of an int, a bool or a float, as int.__round__ and
    # float.__round__ give them; the program runs a class's own __round__ first, and passes the
    # __index__() of an object n. An exact int stays itself where no digits are dropped, as
    # CPython's does; a float rounds half to even, to an int, or with n to a float
    k = dkind(x)
    if not dnum(x) and k != 3:
        raise TypeError("type " + dname(x) + " doesn't define __round__ method")
    if not _rt.null(n) and not dnum(n):
        raise TypeError("'" + dname(n) + "' object cannot be interpreted as an integer")
    # (an n past 64 bits is clipped, as PyNumber_AsSsize_t clips it for float.__round__)
    nd = 0
    if not _rt.null(n):
        if not dwide(n):
            nd = dval(n)
        elif pys_big_cmp(0, dhi(n), 0, _rt.nil()) < 0:
            nd = -9223372036854775807 - 1
        else:
            nd = 9223372036854775807
    if k == 3:
        d = _rt.bits_float(dval(x))
        if not _rt.null(n):
            return pys_dyn_float(pys_round_n(d, nd))
        if promote != 0:
            lo, hi = pys_big_round(d)  # (nearbyint(d)'s value: round(d) from 2**52 on is d)
            return pys_dyn_big(lo, hi)
        return pys_dyn_int(pys_round(d))
    if _rt.null(n) or nd >= 0:
        return x if k == 2 else pys_dyn_int(dval(x))  # (round(True) is 1)
    if promote != 0 or dwide(x):
        return dyn_big_round(x, nd)
    return pys_dyn_int(pys_round_int(dval(x), nd))


def pys_dyn_round(x: _rt.Ptr, n: _rt.Ptr) -> _rt.Ptr:
    return dyn_round(x, n, 0)


def pys_dyn_round_promote(x: _rt.Ptr, n: _rt.Ptr) -> _rt.Ptr:
    return dyn_round(x, n, 1)


# ---------- floats and ints: division, conversion, rounding, comparison ----------
# What Python defines where C does not: a zero divisor, a NaN or an infinity that has no int,
# and a float past 64 bits. The conversions themselves are one instruction where the float is
# in range (_rt.f2i), and libm's rounding only beyond it, out of line: on x86-64 before SSE4.1
# trunc(), floor(), ceil() and nearbyint() are calls, which LLVM would otherwise make ahead of
# the test that almost always avoids them.


def pys_fdiv(a: float, b: float) -> float:
    if b == 0.0:
        raise ZeroDivisionError("float division by zero")
    return _rt.fdiv(a, b)


def pys_f2i(d: float) -> int:
    if d != d:
        raise ValueError("cannot convert float NaN to integer")
    if abs(d) == math.inf:
        raise OverflowError("cannot convert float infinity to integer")
    if not (d >= -9223372036854775808.0 and d < 9223372036854775808.0):
        raise OverflowError("float too large for a 64-bit int")
    return _rt.f2i(d)


@_rt.cold
def cmp_if_whole(i: int, d: float) -> int:
    # pys_cmp_if past 2**53: the whole parts first, then what d has beyond its own
    if d != d:
        return 2
    if d >= 9223372036854775808.0:
        return -1
    if d < -9223372036854775808.0:
        return 1
    t = _rt.ftrunc(d)
    j = _rt.f2i(t)
    if i != j:
        return -1 if i < j else 1
    return -1 if d > t else 1 if d < t else 0


def pys_cmp_if(i: int, d: float) -> int:
    # the exact order of an int and a float: -1, 0, 1, or 2 if unordered. An int of at most 2**53
    # in magnitude converts exactly, so comparing floats decides (with a NaN, none holds)
    if _rt.ule(_rt.wrap_add(i, 9007199254740992), 18014398509481984):
        x = float(i)
        return -1 if d > x else 1 if d < x else 0 if d == x else 2
    return cmp_if_whole(i, d)


@_rt.cold
def round_far(d: float) -> int:
    return pys_f2i(_rt.frint(d))


def pys_round(d: float) -> int:
    # round(d): half to even. Below 2**52 in magnitude, adding and then subtracting 2**52 with
    # d's sign rounds d to a whole float in the default rounding mode, exactly; from there d is whole
    if abs(d) < 4503599627370496.0:
        big = _rt.copysign(4503599627370496.0, d)
        r = d + big
        return _rt.f2i(r - big)
    return round_far(d)


@_rt.cold
def floor_far(d: float) -> int:
    return pys_f2i(_rt.ffloor(d))


@_rt.cold
def ceil_far(d: float) -> int:
    return pys_f2i(_rt.fceil(d))


@_rt.cold
def trunc_far(d: float) -> int:
    return pys_f2i(_rt.ftrunc(d))


@_rt.unchecked
def pys_floor(d: float) -> int:
    # math.floor(d): where the conversion is defined it truncates toward 0, and a negative d
    # below its truncation is one less (a NaN fails both tests)
    if d >= -9223372036854775808.0 and d < 9223372036854775808.0:
        t = _rt.f2i(d)
        return t - (1 if d < float(t) else 0)
    return floor_far(d)


@_rt.unchecked
def pys_ceil(d: float) -> int:
    # math.ceil(d): as pys_floor, one more above the truncation
    if d >= -9223372036854775808.0 and d < 9223372036854775808.0:
        t = _rt.f2i(d)
        return t + (1 if d > float(t) else 0)
    return ceil_far(d)


def pys_m_trunc(x: float) -> int:
    # math.trunc(x): the conversion truncates wherever it is defined
    if x >= -9223372036854775808.0 and x < 9223372036854775808.0:
        return _rt.f2i(x)
    return trunc_far(x)


def pys_m_isfinite(x: float) -> int:
    return 1 if abs(x) < math.inf else 0


def pys_m_isinf(x: float) -> int:
    return 1 if abs(x) == math.inf else 0


def pys_m_isnan(x: float) -> int:
    return 1 if x != x else 0


def pys_m_copysign(x: float, y: float) -> float:
    return _rt.copysign(x, y)
