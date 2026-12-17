# pystachy: dynamic-any
from typing import Any

def t_rem_big(x: int, y: float) -> bool:
    a: Any = x % (1 << 50)
    b: Any = x
    return a is b


def t_add0(x: int, y: float) -> bool:
    a: Any = x + 0
    b: Any = x
    return a is b


def t_sub0(x: int, y: float) -> bool:
    a: Any = x - 0
    b: Any = x
    return a is b


def t_mul1(x: int, y: float) -> bool:
    a: Any = x * 1
    b: Any = x
    return a is b


def t_floordiv1(x: int, y: float) -> bool:
    a: Any = x // 1
    b: Any = x
    return a is b


def t_lshift0(x: int, y: float) -> bool:
    a: Any = x << 0
    b: Any = x
    return a is b


def t_rshift0(x: int, y: float) -> bool:
    a: Any = x >> 0
    b: Any = x
    return a is b


def t_or0(x: int, y: float) -> bool:
    a: Any = x | 0
    b: Any = x
    return a is b


def t_and_m1(x: int, y: float) -> bool:
    a: Any = x & -1
    b: Any = x
    return a is b


def t_xor0(x: int, y: float) -> bool:
    a: Any = x ^ 0
    b: Any = x
    return a is b


def t_pow1(x: int, y: float) -> bool:
    a: Any = x ** 1
    b: Any = x
    return a is b


def t_abs(x: int, y: float) -> bool:
    a: Any = abs(x)
    b: Any = x
    return a is b


def t_pos(x: int, y: float) -> bool:
    a: Any = +x
    b: Any = x
    return a is b


def t_int(x: int, y: float) -> bool:
    a: Any = int(x)
    b: Any = x
    return a is b


def t_round(x: int, y: float) -> bool:
    a: Any = round(x)
    b: Any = x
    return a is b


def t_max(x: int, y: float) -> bool:
    a: Any = max(x, 1)
    b: Any = x
    return a is b


def t_min(x: int, y: float) -> bool:
    a: Any = min(x, 1 << 60)
    b: Any = x
    return a is b


def t_range_stop(x: int, y: float) -> bool:
    a: Any = range(x).stop
    b: Any = x
    return a is b


def t_divmod_r(x: int, y: float) -> bool:
    a: Any = divmod(x, 1 << 50)[1]
    b: Any = x
    return a is b


def t_ifexp(x: int, y: float) -> bool:
    a: Any = x if x else 0
    b: Any = x
    return a is b


def t_or(x: int, y: float) -> bool:
    a: Any = x or 0
    b: Any = x
    return a is b


def t_f_mul1(x: int, y: float) -> bool:
    a: Any = y * 1.0
    b: Any = y
    return a is b


def t_f_pos(x: int, y: float) -> bool:
    a: Any = +y
    b: Any = y
    return a is b


def t_f_float(x: int, y: float) -> bool:
    a: Any = float(y)
    b: Any = y
    return a is b


def t_f_abs(x: int, y: float) -> bool:
    a: Any = abs(y)
    b: Any = y
    return a is b


def t_f_max(x: int, y: float) -> bool:
    a: Any = max(y, 0.5)
    b: Any = y
    return a is b


def t_f_min(x: int, y: float) -> bool:
    a: Any = min(y, 1e300)
    b: Any = y
    return a is b


def t_f_round(x: int, y: float) -> bool:
    a: Any = round(y, 5)
    b: Any = y
    return a is b


n = int("10000000000")
f = float("12345.5")
out: list[str] = []
try:
    out.append("rem_big=" + str(t_rem_big(n, f)))
except Exception as e:
    out.append("rem_big=" + type(e).__name__)
try:
    out.append("add0=" + str(t_add0(n, f)))
except Exception as e:
    out.append("add0=" + type(e).__name__)
try:
    out.append("sub0=" + str(t_sub0(n, f)))
except Exception as e:
    out.append("sub0=" + type(e).__name__)
try:
    out.append("mul1=" + str(t_mul1(n, f)))
except Exception as e:
    out.append("mul1=" + type(e).__name__)
try:
    out.append("floordiv1=" + str(t_floordiv1(n, f)))
except Exception as e:
    out.append("floordiv1=" + type(e).__name__)
try:
    out.append("lshift0=" + str(t_lshift0(n, f)))
except Exception as e:
    out.append("lshift0=" + type(e).__name__)
try:
    out.append("rshift0=" + str(t_rshift0(n, f)))
except Exception as e:
    out.append("rshift0=" + type(e).__name__)
try:
    out.append("or0=" + str(t_or0(n, f)))
except Exception as e:
    out.append("or0=" + type(e).__name__)
try:
    out.append("and_m1=" + str(t_and_m1(n, f)))
except Exception as e:
    out.append("and_m1=" + type(e).__name__)
try:
    out.append("xor0=" + str(t_xor0(n, f)))
except Exception as e:
    out.append("xor0=" + type(e).__name__)
try:
    out.append("pow1=" + str(t_pow1(n, f)))
except Exception as e:
    out.append("pow1=" + type(e).__name__)
try:
    out.append("abs=" + str(t_abs(n, f)))
except Exception as e:
    out.append("abs=" + type(e).__name__)
try:
    out.append("pos=" + str(t_pos(n, f)))
except Exception as e:
    out.append("pos=" + type(e).__name__)
try:
    out.append("int=" + str(t_int(n, f)))
except Exception as e:
    out.append("int=" + type(e).__name__)
try:
    out.append("round=" + str(t_round(n, f)))
except Exception as e:
    out.append("round=" + type(e).__name__)
try:
    out.append("max=" + str(t_max(n, f)))
except Exception as e:
    out.append("max=" + type(e).__name__)
try:
    out.append("min=" + str(t_min(n, f)))
except Exception as e:
    out.append("min=" + type(e).__name__)
try:
    out.append("range_stop=" + str(t_range_stop(n, f)))
except Exception as e:
    out.append("range_stop=" + type(e).__name__)
try:
    out.append("divmod_r=" + str(t_divmod_r(n, f)))
except Exception as e:
    out.append("divmod_r=" + type(e).__name__)
try:
    out.append("ifexp=" + str(t_ifexp(n, f)))
except Exception as e:
    out.append("ifexp=" + type(e).__name__)
try:
    out.append("or=" + str(t_or(n, f)))
except Exception as e:
    out.append("or=" + type(e).__name__)
try:
    out.append("f_mul1=" + str(t_f_mul1(n, f)))
except Exception as e:
    out.append("f_mul1=" + type(e).__name__)
try:
    out.append("f_pos=" + str(t_f_pos(n, f)))
except Exception as e:
    out.append("f_pos=" + type(e).__name__)
try:
    out.append("f_float=" + str(t_f_float(n, f)))
except Exception as e:
    out.append("f_float=" + type(e).__name__)
try:
    out.append("f_abs=" + str(t_f_abs(n, f)))
except Exception as e:
    out.append("f_abs=" + type(e).__name__)
try:
    out.append("f_max=" + str(t_f_max(n, f)))
except Exception as e:
    out.append("f_max=" + type(e).__name__)
try:
    out.append("f_min=" + str(t_f_min(n, f)))
except Exception as e:
    out.append("f_min=" + type(e).__name__)
try:
    out.append("f_round=" + str(t_f_round(n, f)))
except Exception as e:
    out.append("f_round=" + type(e).__name__)
print(" ".join(out))
