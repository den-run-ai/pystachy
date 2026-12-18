# pystachy: dynamic-any
# Documented deviation (docs/dynamic-any.md#formatting-attributes-and-unsupported-values): map()
# or filter() assigned to a slice of a bytearray held in Any has all its items taken before the
# first is checked, where CPython stops at the first that is not a byte (here, CPython does not
# print "value 65"). The bytearray is unchanged and the ValueError agrees. A generator expression
# and the other iterator calls are taken one item at a time (strings/bytearray_any_setslice_lazy.py).
from typing import Any


def value(x: int) -> int:
    print("value", x)
    return x


def make(s: bytes) -> Any:
    return bytearray(s)


ba = make(b"xyz")
try:
    ba[:] = map(value, [300, 65])
except ValueError as e:
    print("ValueError", e)
print(ba)
