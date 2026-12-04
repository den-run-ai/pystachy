# pystachy: python-int
import sys

# The recorder runs from the repository root. Only CPython needs the twin on its path.
if sys.implementation.name == "cpython":
    sys.path.insert(0, "tools/rt_cpython")

from pystachy_json import decode

value = decode('9223372036854775807', int)
print(value, value + 1)
for text in ('9223372036854775808', '-9223372036854775809', '9' * 5000):
    try:
        print("accepted", decode(text, int))
    except OverflowError as exc:
        print(type(exc).__name__, str(exc))
