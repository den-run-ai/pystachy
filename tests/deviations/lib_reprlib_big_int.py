# pystachy: python-int
# Documented deviation (lib/compatibility.md#reprlib): reprlib writes an int whose decimal text has
# more than 4,300 digits, which repr() refuses, as "<int instance with roughly N digits (limit at
# 4300) at 0x...>", where CPython counts the digits with math.log10(); Pystachy's math.log10()
# takes no promoting int past 64 bits and raises OverflowError (docs/python-int.md). CPython
# prints "<int instance with roughly 5001 digits" and True; a shorter int is written as CPython does
import reprlib

print(reprlib.repr(10 ** 100))
try:
    s = reprlib.repr(10 ** 5000)
    print(s[:40], s.endswith(">"))
except OverflowError as e:
    print("OverflowError:", e)
