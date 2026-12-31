# pystachy: python-int
# reprlib writes an int whose decimal text has more than 4,300 digits, which repr() refuses, as
# "<int instance with roughly N digits (limit at 4300) at 0x...>", counting the digits with
# math.log10() of the promoting int, as CPython does; a shorter int is written as CPython does
import reprlib

print(reprlib.repr(10 ** 100))
try:
    s = reprlib.repr(10 ** 5000)
    print(s[:40], s.endswith(">"))
except OverflowError as e:
    print("OverflowError:", e)
