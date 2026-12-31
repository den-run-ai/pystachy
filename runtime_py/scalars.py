"""Scalars and integers: a part of the runtime written in the subset, which runtime.py names.

Sections:
    scalar math (native ABI, no heap allocations)
    checked integer arithmetic and unsigned range arithmetic
    the math module's integer functions
    any, all and the sums of ints
    sum of floats
    math.fsum and math.prod
    math.hypot, math.dist and math.fma

tools/split_runtime.py writes this docstring and the imports below it from its table of
sections; run it with --fix after adding a section or using a name of another part.
"""
import math

import _rt


# ---------- scalar math (native ABI, no heap allocations) ----------
# Preserve the C helpers' literal constants and operation ordering.


def pys_m_degrees(x: float) -> float:
    return x * (180.0 / 3.141592653589793)


def pys_m_radians(x: float) -> float:
    return x * (3.141592653589793 / 180.0)


# Derived from CPython's Modules/mathmodule.c, math_isclose_impl.
# Copyright (c) 2001-2024 Python Software Foundation; All Rights Reserved.
# Used under the PSF License Agreement; see THIRD_PARTY_NOTICES.
def pys_m_isclose(a: float, b: float, rel_tol: float, abs_tol: float) -> int:
    # CPython's math.isclose order: reject negative tolerances, including -inf.
    # NaNs are intentionally not rejected by that comparison.
    if rel_tol < 0.0 or abs_tol < 0.0:
        raise ValueError("tolerances must be non-negative")
    if a == b:
        return 1  # same-signed infinities compare equal
    if math.isinf(a) or math.isinf(b):
        return 0
    diff = abs(b - a)
    # Separate exits preserve this short circuit through runtime preoptimization.
    if diff <= abs(rel_tol * b):
        return 1
    if diff <= abs(rel_tol * a):
        return 1
    return 1 if diff <= abs_tol else 0


# ---------- checked integer arithmetic and unsigned range arithmetic ----------


def pys_floordiv(a: int, b: int) -> int:
    # Handle -1 before computing a remainder, so the two instructions below can share one
    # hardware division. sdiv(a, -1) is a checked negation, including MIN's overflow.
    if b == -1:
        return _rt.sdiv(a, -1)
    q = _rt.sdiv(a, b)
    # Signed division truncates toward zero. A negative, non-integral quotient is one lower.
    if _rt.srem(a, b) != 0 and (a ^ b) < 0:
        return _rt.wrap_sub(q, 1)
    return q


def pys_mod(a: int, b: int) -> int:
    if b == -1:
        return 0
    r = _rt.srem(a, b)
    # The machine remainder has the dividend's sign; Python's has the divisor's.
    if r == 0 or (r ^ b) >= 0:
        return r
    return _rt.wrap_add(r, b)


def pys_int_bit_length(a: int) -> int:
    # Count bits of the magnitude, including 2**63 for the most negative int.
    x = _rt.wrap_sub(0, a) if a < 0 else a
    # Setting bit 0 preserves the highest set bit and gives zero an index of 0.
    highest = _rt.wrap_sub(63, _rt.ctlz(x | 1))
    return _rt.wrap_add(highest, int(a != 0))


def pys_int_bit_count(a: int) -> int:
    x = _rt.wrap_sub(0, a) if a < 0 else a
    return _rt.ctpop(x)


def pys_pow(a: int, b: int) -> int:
    if b < 0:
        if a == 0:
            raise ZeroDivisionError("0.0 cannot be raised to a negative power")
        raise ValueError("negative exponent for int ** int")
    r = 1
    x = a
    if a == 0 or a == 1:
        return a if b != 0 else 1
    if a == -1:
        return -1 if b & 1 else 1
    while True:  # |a| >= 2: either the result fits or checked multiplication raises
        if b & 1:
            r *= x
        b = _rt.lshr(b, 1)
        if b == 0:
            return r
        x *= x


def pys_idiv(a: int, b: int) -> float:
    if b == 0:
        raise ZeroDivisionError("division by zero")
    # Bias the exactly representable interval [-2**53, 2**53) to [0, 2**54).
    if _rt.lshr(_rt.wrap_add(a, 9007199254740992) | _rt.wrap_add(b, 9007199254740992), 54) == 0:
        return _rt.fdiv(float(a), float(b))
    x = _rt.wrap_sub(0, a) if a < 0 else a
    y = _rt.wrap_sub(0, b) if b < 0 else b
    # For a nonzero dividend, keep at least 55 quotient bits: 53 significand bits plus round and sticky.
    shift = max(0, 55 + _rt.ctlz(x) - _rt.ctlz(y))
    part = _rt.shl(x, shift)  # _rt.shl shifts a word by shift modulo 64
    if shift < 64:
        # Two right shifts give zero at shift == 0, where a shift by 64 would wrap.
        hi = _rt.lshr(_rt.lshr(x, 1), 63 - shift)
        lo = part
    else:
        # The first 64 shifts move x into the high word; part applies the remaining shifts.
        hi = part
        lo = 0
    q = _rt.udiv_wide(hi, lo, y)
    # The remainder is smaller than 2**64, so its low word alone tells us whether it is nonzero.
    if _rt.wrap_mul(q, y) != lo:
        q |= 1
    # Only a quotient of 2**63 has its sign bit set; its signed float conversion is exactly -2**63.
    # Give the power-of-two scale the result sign, including for a zero dividend.
    scale_bits = _rt.shl(1023 - shift, 52) | ((a ^ b) & (-9223372036854775807 - 1))
    return abs(float(q)) * _rt.bits_float(scale_bits)


def mulmod(a: int, b: int, n: int) -> int:
    # a * b % n of 64-bit patterns as unsigned ints: the product has 128 bits
    return _rt.urem_wide(_rt.mul_hi(a, b), _rt.wrap_mul(a, b), n)


def pys_powmod(a: int, b: int, m: int) -> int:
    # pow(a, b, m) as CPython's long_pow: the result has the sign of m. The modulus is taken as
    # an unsigned int, which holds the 2**63 of -2**63, and so are the values below it
    if m == 0:
        raise ValueError("pow() 3rd argument cannot be 0")
    n = _rt.wrap_sub(0, m) if m < 0 else m
    if n == 1:
        return 0
    x = _rt.urem(a, n)
    if a < 0:
        x = _rt.urem(_rt.wrap_sub(0, a), n)
        if x != 0:
            x = _rt.wrap_sub(n, x)
    e = b
    if b < 0:
        # a negative exponent: the power of x's inverse modulo n (long_invmod), by Euclid's
        # algorithm. s and t are the coefficients of x in p and q, below n in magnitude; the
        # last t alone, which nothing reads, may be n itself and wrap
        p = x
        q = n
        s = 1
        t = 0
        while q != 0:
            d = _rt.udiv(p, q)
            u = _rt.wrap_sub(p, _rt.wrap_mul(d, q))
            w = _rt.wrap_sub(s, _rt.wrap_mul(d, t))
            p = q
            q = u
            s = t
            t = w
        if p != 1:
            raise ValueError("base is not invertible for the given modulus")
        x = _rt.wrap_add(s, n) if s < 0 else s
        e = _rt.wrap_sub(0, b)
    r = 1
    while e != 0:
        if e & 1:
            r = mulmod(r, x, n)
        x = mulmod(x, x, n)
        e = _rt.lshr(e, 1)
    return _rt.wrap_sub(r, n) if m < 0 and r != 0 else r


def pys_shl(a: int, b: int) -> int:
    if b < 0:
        raise ValueError("negative shift count")
    if b < 64:
        shifted = _rt.shl(a, b)
        # Shifting back restores a exactly when no significant bit was lost.
        if _rt.ashr(shifted, b) == a:
            return shifted
    elif a == 0:
        return 0
    raise OverflowError("integer result does not fit in 64 bits")


def pys_shr(a: int, b: int) -> int:
    if b < 0:
        raise ValueError("negative shift count")
    return _rt.ashr(a, b if b < 63 else 63)


def pys_round_int(x: int, n: int) -> int:
    # round(x, n) of an int: x, or for n < 0 the nearest multiple of m = 10**-n, ties to the even
    # multiple. 10**19 is past 2**63 and 10**20 past 2**64: there x rounds to 0, or to 10**19 or
    # its negative, which no 64-bit int holds
    if n >= 0:
        return x
    if n < -19:
        return 0
    if n == -19:
        if x > 5000000000000000000 or x < -5000000000000000000:
            raise OverflowError("integer result does not fit in 64 bits")
        return 0
    m = 1
    for _ in range(-n):
        m *= 10
    q = x // m
    r = x % m  # x = q * m + r, 0 <= r < m (q * m itself may be below -2**63)
    if 2 * r > m or (2 * r == m and q & 1 != 0):
        q += 1
    return q * m


def pys_range_len(a: int, b: int, s: int) -> int:
    if s == 0:
        raise ValueError("range() arg 3 must not be zero")
    if s > 0:
        if a >= b:
            return 0
        d = _rt.wrap_sub(b, a)
        st = s
    else:
        if a <= b:
            return 0
        d = _rt.wrap_sub(a, b)
        st = _rt.wrap_sub(0, s)
    # Both the distance and count may exceed INT64_MAX. Keep their unsigned
    # 64-bit patterns; callers, including iterators, already use that ABI.
    return _rt.wrap_add(_rt.udiv(_rt.wrap_sub(d, 1), st), 1)


def pys_range_has(x: int, a: int, b: int, s: int) -> int:
    if s == 0:
        raise ValueError("range() arg 3 must not be zero")
    if s > 0:
        if x < a or x >= b:
            return 0
        d = _rt.wrap_sub(x, a)
        st = s
    else:
        if x <= b or x > a:
            return 0
        d = _rt.wrap_sub(a, x)
        st = _rt.wrap_sub(0, s)
    return 1 if _rt.urem(d, st) == 0 else 0


# ---------- the math module's integer functions ----------
# The subset's arithmetic is checked, so an int result that does not fit in 64 bits raises
# CPython's OverflowError where runtime.c had to test for it by hand. There are no unsigned or
# 128-bit ints: gcd divides unsigned 64-bit patterns with _rt.urem (|-2**63| fits in them), and
# comb asks _rt.mul_ovf before it multiplies.


def pys_m_gcd(a: int, b: int) -> int:
    x = _rt.wrap_sub(0, a) if a < 0 else a  # |a| as an unsigned 64-bit pattern
    y = _rt.wrap_sub(0, b) if b < 0 else b
    while y != 0:
        t = _rt.urem(x, y)
        x = y
        y = t
    if x < 0:
        raise OverflowError("integer result does not fit in 64 bits")  # gcd(-2**63, 0) = 2**63
    return x


def pys_m_lcm(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    r = a // pys_m_gcd(a, b) * b
    return -r if r < 0 else r


def pys_m_isqrt(n: int) -> int:
    if n < 0:
        raise ValueError("isqrt() argument must be nonnegative")
    # the float root is within one of the answer; squares fix it up, which cost less than quotients
    # (mul_ovf: a square past the largest int is past n)
    r = int(math.sqrt(float(n)))
    while _rt.mul_ovf(r, r) or r * r > n:
        r -= 1
    while not _rt.mul_ovf(r + 1, r + 1) and (r + 1) * (r + 1) <= n:
        r += 1
    return r


def pys_m_factorial(n: int) -> int:
    if n < 0:
        raise ValueError("factorial() not defined for negative values")
    r = 1
    for i in range(2, n + 1):
        r *= i
    return r


def nonneg(n: int, k: int) -> None:
    if n < 0:
        raise ValueError("n must be a non-negative integer")
    if k < 0:
        raise ValueError("k must be a non-negative integer")


def pys_m_comb(n: int, k: int) -> int:
    nonneg(n, k)
    if k > n:
        return 0
    if k > n - k:
        k = n - k
    # r = C(n - k + i, i) after step i, which never exceeds the result. i divides r * m, so where
    # that product overflows, r * m // i is r // i * m + r % i * m // i, and no step overflows
    # unless the result does (r % i * m < i * m, and where i * m reaches 2**63 so does C(n, k)).
    # All are positive: unsigned division, which is much faster than floor division
    r = 1
    for i in range(1, k + 1):
        m = n - k + i
        if _rt.mul_ovf(r, m):
            r = _rt.udiv(r, i) * m + _rt.udiv(_rt.urem(r, i) * m, i)
        else:
            r = _rt.udiv(r * m, i)
    return r


def pys_m_perm(n: int, k: int) -> int:
    nonneg(n, k)
    if k > n:
        return 0
    r = 1
    for i in range(k):
        r *= n - i
    return r


# ---------- any, all and the sums of ints ----------
# A list of ints or bools holds each item in an 8-byte slot. From an int start, sum() adds them
# with the checked arithmetic; from a float start, each as a float, without compensation. (For
# the sums and the product of a list that may hold an int past 64 bits, the compiler first calls
# pys_list_narrow, which refuses one: NARROWED.)


def pys_any(xs: list[int]) -> int:
    for x in xs:
        if x != 0:
            return 1
    return 0


def pys_all(xs: list[int]) -> int:
    for x in xs:
        if x == 0:
            return 0
    return 1


def pys_sum_int(xs: list[int], s: int) -> int:
    for x in xs:
        s += x
    return s


def pys_sum_int_float(xs: list[int], s: float) -> float:
    for x in xs:
        s += float(x)
    return s


# ---------- sum of floats ----------
# CPython's compensated (Neumaier) sum, preserving the C implementation's
# arithmetic order. An integer start adds its first float without compensation.


def pys_sum_float(xs: list[float], s: float) -> float:
    c = 0.0
    for x in xs:
        t = s + x
        if abs(s) >= abs(x):
            c += (s - t) + x
        else:
            c += (x - t) + s
        s = t
    return s + c if c != 0.0 and math.isfinite(c) else s


def pys_sum_float_int(xs: list[float], start: int) -> float:
    if len(xs) == 0:
        return float(start)
    s = float(start) + xs[0]
    c = 0.0
    for i in range(1, len(xs)):
        x = xs[i]
        t = s + x
        if abs(s) >= abs(x):
            c += (s - t) + x
        else:
            c += (x - t) + s
        s = t
    return s + c if c != 0.0 and math.isfinite(c) else s


# ---------- math.fsum and math.prod ----------
# fsum is CPython's math_fsum, Shewchuk's exact summation: the partials hold the sum so far
# exactly, as nonzero, nonoverlapping floats increasing in magnitude, and are rounded once at the
# end; infs and nans are summed apart. prod multiplies left to right, ints with the checked
# arithmetic. Where CPython makes a float of an int item (in fsum, and in a product with a
# float), the compiler passes the list through pys_m_floats.


def pys_m_fsum(xs: list[float]) -> float:
    p: list[float] = []
    for v in xs:
        pys_m_fsum_add(p, v)
    return pys_m_fsum_end(p)


def pys_m_fsum_add(p: list[float], v: float) -> None:
    # one item of math_fsum's loop, added as it comes: an intermediate overflow is raised at the
    # item that causes it, before the next is taken. p is empty before the first; then p[0] is the
    # sum of the infs and nans, p[1] that of the infs (a nan if both signs occur) and p[2:] the
    # partials
    if len(p) == 0:
        p.append(0.0)
        p.append(0.0)
    x = v
    i = 2
    for j in range(2, len(p)):
        y = p[j]
        if abs(x) < abs(y):
            t = x
            x = y
            y = t
        hi = x + y
        lo = y - (hi - x)
        if lo != 0.0:
            p[i] = lo
            i += 1
        x = hi
    while len(p) > i:
        p.pop()
    if x != 0.0:
        if not math.isfinite(x):
            # an inf or a nan, or a sum past the largest float
            if math.isfinite(v):
                raise OverflowError("intermediate overflow in fsum")
            if math.isinf(v):
                p[1] += v
            p[0] += v
            while len(p) > 2:
                p.pop()
        else:
            p.append(x)


def pys_m_fsum_end(p: list[float]) -> float:
    # the sum of the items pys_m_fsum_add took into p, rounded once
    if len(p) == 0:
        return 0.0
    if p[0] != 0.0:
        if math.isnan(p[1]):
            raise ValueError("-inf + inf in fsum")
        return p[0]
    n = len(p)
    hi = 0.0
    lo = 0.0
    if n > 2:
        # the partials from the largest down, while their sum is exact
        n -= 1
        hi = p[n]
        while n > 2:
            x = hi
            n -= 1
            y = p[n]
            hi = x + y
            lo = y - (hi - x)
            if lo != 0.0:
                break
        # half-even rounding across the partials: the rest of them may break a tie
        if n > 2 and ((lo < 0.0 and p[n - 1] < 0.0) or (lo > 0.0 and p[n - 1] > 0.0)):
            y = lo * 2.0
            x = hi + y
            if y == x - hi:
                hi = x
    return hi


def pys_m_prod_int(xs: list[int], start: int) -> int:
    r = start
    for x in xs:
        r *= x
    return r


def pys_m_prod_float(xs: list[float], start: float) -> float:
    r = start
    for x in xs:
        r *= x
    return r


def pys_m_floats(xs: list[int]) -> list[float]:
    return [float(x) for x in xs]


# ---------- math.hypot, math.dist and math.fma ----------
# hypot and dist are CPython's vector_norm, not libm's hypot, so that the last bit agrees: the
# coordinates are scaled by a power of two so that the largest is in [0.5, 1), which loses
# nothing; each square is exact as a float and what fma() shows the float left out; the squares
# are summed from 1.0, which keeps every sum exact but for what the two frac sums gather; and the
# square root gets one correction from the difference of its square. It never raises: the result
# is inf where a coordinate is, else nan where one is. The largest coordinate is found in a
# first pass over the list, so that no copy of the coordinates is needed.
# Derived from CPython's Modules/mathmodule.c, vector_norm.
# Copyright (c) 2001-2024 Python Software Foundation; All Rights Reserved.
# Used under the PSF License Agreement; see THIRD_PARTY_NOTICES.


def norm_tiny(max: float) -> bool:
    # max > 0 is below 2**-1024: frexp()'s exponent e of it is below -1023, and no float is
    # 2**-e. Such coordinates are first divided by 2**-1022, the smallest normal float, exactly
    return _rt.float_bits(max) < 1125899906842624  # (2**50)


def norm_scale(max: float) -> float:
    # ldexp(1.0, -e) for the e of frexp(max), 2**-1024 <= max < 2**1024: max * scale is in [0.5, 1)
    b = _rt.float_bits(max)
    be = _rt.lshr(b, 52)  # (the exponent's bits: max > 0)
    if be >= 2045:
        return _rt.bits_float(_rt.shl(1, 2096 - be))  # 2**-1023 and 2**-1024, which are subnormal
    if be == 0:
        return _rt.bits_float(_rt.shl(2046 if b < 2251799813685248 else 2045, 52))  # (max is; 2**51)
    return _rt.bits_float(_rt.shl(2045 - be, 52))


def norm_done(csum: float, frac1: float, frac2: float, scale: float) -> float:
    h = _rt.sqrt(csum - 1.0 + (frac1 + frac2))
    hi = -h * h
    frac1 += _rt.fma(-h, h, -hi)
    t = csum + hi
    frac2 += (csum - t) + hi
    x = t - 1.0 + (frac1 + frac2)
    h += _rt.fdiv(x, 2.0 * h)  # (h and scale are above zero: nothing to check)
    return _rt.fdiv(h, scale)


def norm_small(p: list[float], q: list[float], paired: bool, max: float) -> float:
    # the norm of p, or of p - q, where the largest coordinate is below 2**-1024 (norm_tiny): each
    # is divided by 2**-1022 first, exactly, and the result multiplied by it. It has a loop of
    # its own, so that the others do no more for each coordinate than scale it
    scale = norm_scale(max / 2.2250738585072014e-308)
    csum = 1.0
    frac1 = 0.0
    frac2 = 0.0
    for i in range(len(p)):
        c = p[i] - q[i] if paired else p[i]
        v = abs(c) / 2.2250738585072014e-308 * scale
        hi = v * v
        frac1 += _rt.fma(v, v, -hi)
        t = csum + hi
        frac2 += (csum - t) + hi
        csum = t
    return 2.2250738585072014e-308 * norm_done(csum, frac1, frac2, scale)


def norm_pair(a: float, b: float, max: float) -> float:
    # the norm of two coordinates, a and b >= 0, whose largest is max >= 2**-1024
    scale = norm_scale(max)
    csum = 1.0
    frac1 = 0.0
    frac2 = 0.0
    v = a * scale
    hi = v * v
    frac1 += _rt.fma(v, v, -hi)
    t = csum + hi
    frac2 += (csum - t) + hi
    csum = t
    v = b * scale
    hi = v * v
    frac1 += _rt.fma(v, v, -hi)
    t = csum + hi
    frac2 += (csum - t) + hi
    return norm_done(t, frac1, frac2, scale)


def pys_m_hypot(x: float, y: float) -> float:
    a = abs(x)
    b = abs(y)
    max = 0.0
    if a > max:
        max = a
    if b > max:  # (a nan is never the max)
        max = b
    if math.isinf(max):
        return max
    if math.isnan(x) or math.isnan(y):
        return _rt.bits_float(9221120237041090560)  # (a quiet nan, 0x7ff8 << 48)
    if max == 0.0:
        return max
    if norm_tiny(max):
        d = 2.2250738585072014e-308
        return d * norm_pair(a / d, b / d, max / d)
    return norm_pair(a, b, max)


def pys_m_hypot_list(p: list[float]) -> float:
    max = 0.0
    nan = False
    for c in p:
        v = abs(c)
        if v != v:
            nan = True
        if v > max:
            max = v
    if math.isinf(max):
        return max
    if nan:
        return _rt.bits_float(9221120237041090560)
    if max == 0.0 or len(p) <= 1:
        return max
    if norm_tiny(max):
        return norm_small(p, p, False, max)
    scale = norm_scale(max)
    csum = 1.0
    frac1 = 0.0
    frac2 = 0.0
    for c in p:
        v = abs(c) * scale
        hi = v * v
        frac1 += _rt.fma(v, v, -hi)
        t = csum + hi
        frac2 += (csum - t) + hi
        csum = t
    return norm_done(csum, frac1, frac2, scale)


def pys_m_dist(p: list[float], q: list[float]) -> float:
    n = len(p)
    if n != len(q):
        raise ValueError("both points must have the same number of dimensions")
    max = 0.0
    nan = False
    for i in range(n):
        v = abs(p[i] - q[i])
        if v != v:
            nan = True
        if v > max:
            max = v
    if math.isinf(max):
        return max
    if nan:
        return _rt.bits_float(9221120237041090560)
    if max == 0.0 or n <= 1:
        return max
    if norm_tiny(max):
        return norm_small(p, q, True, max)
    scale = norm_scale(max)
    csum = 1.0
    frac1 = 0.0
    frac2 = 0.0
    for i in range(n):
        v = abs(p[i] - q[i]) * scale
        hi = v * v
        frac1 += _rt.fma(v, v, -hi)
        t = csum + hi
        frac2 += (csum - t) + hi
        csum = t
    return norm_done(csum, frac1, frac2, scale)


def pys_m_fma(x: float, y: float, z: float) -> float:
    # x * y + z, rounded once
    r = _rt.fma(x, y, z)
    if math.isnan(r) and not math.isnan(x) and not math.isnan(y) and not math.isnan(z):
        raise ValueError("invalid operation in fma")
    if math.isinf(r) and math.isfinite(x) and math.isfinite(y) and math.isfinite(z):
        raise OverflowError("overflow in fma")
    return r
