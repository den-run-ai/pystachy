# pystachy: dynamic-any
# An emptied list's identity companion is the constant of its kind, which nothing writes: the
# CPython ffi twin's copy back after a C call leaves an emptied list of floats or ints as it is,
# and the list takes items and identities again after it.
from typing import Any
from ffi import c_int64, c_size_t, extern


@extern("libpystachy-ffitest.so")
def ffi_sum(x: list[float], n: c_size_t) -> float: ...


@extern("libpystachy-ffitest.so")
def ffi_isum(x: list[c_int64], n: c_size_t) -> c_int64: ...


def same(a: Any, b: Any) -> bool:
    return a is b


xs: list[float] = [1.5, 2.5]
print("floats", same(xs[0], xs[0]), same(xs[0], xs[1]), ffi_sum(xs, len(xs)))
xs.clear()
print("emptied", ffi_sum(xs, 0), xs, len(xs))
print("twice", ffi_sum(xs, 0), xs)
xs.append(3.5)
xs.append(4.0)
print("again", same(xs[0], xs[0]), same(xs[0], xs[1]), ffi_sum(xs, len(xs)), xs)
value: Any = int("1000")
ints: list[int] = [value, 7]
print("ints", same(ints[0], value), ffi_isum(ints, len(ints)))
ints.pop()
ints.pop()
print("ints emptied", ffi_isum(ints, 0), ints)
ints.append(value)
print("ints again", same(ints[0], value), same(ints[0], ints[0]), ffi_isum(ints, 1), ints)
