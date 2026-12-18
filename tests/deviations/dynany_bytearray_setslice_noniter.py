# pystachy: dynamic-any
# Documented deviation (docs/dynamic-any.md#formatting-attributes-and-unsupported-values): an
# object held in Any whose class can neither be iterated nor taken as a number, assigned to a
# slice of a bytearray held in Any, raises the run time's TypeError "'Plain' object is not
# iterable", where CPython's says "cannot convert 'Plain' object to bytearray". The exception
# type agrees; a typed object, None and an Any None give CPython's text
# (strings/bytearray_any_setslice_noniter.py), and a number CPython's own TypeError
# (strings/bytearray_any_setslice_number.py).
from typing import Any


class Plain:
    pass


def make(s: bytes) -> Any:
    return bytearray(s)


ba = make(b"xyz")
o: Any = Plain()
try:
    ba[0:1] = o
except TypeError as e:
    print("TypeError", e)
print(ba)
