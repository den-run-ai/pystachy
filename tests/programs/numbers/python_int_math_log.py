# pystachy: python-int
# math.log, log2 and log10 of an int past 64 bits, as CPython's loghelper takes an int: the
# logarithm of the int as a float, or where that float would overflow, of its fraction plus its
# exponent's; ValueError for an int that is not positive; log(x, base) of such ints too
import math

values = [10 ** 400, 2 ** 300, 2 ** 1024, 2 ** 1024 - 1, 2 ** 1023 + 1, 3 ** 700, 7 ** 999, 10 ** 30, 2 ** 64 + 1]
for v in values:
    print(math.log(v), math.log2(v), math.log10(v))
print(int(math.log10(10 ** 400)), math.log2(2 ** 300))
print(math.log(10 ** 400, 10), math.log(2 ** 100, 2), math.log(8, 2 ** 70), math.log(10 ** 50, 2.5))
print(math.log10(10 ** 5), math.log2(1024), math.log(7))
for bad in [0, -(10 ** 30), -5]:
    for k in range(3):
        try:
            print(math.log(bad) if k == 0 else math.log2(bad) if k == 1 else math.log10(bad))
        except ValueError as e:
            print("ValueError", e)
try:
    print(math.log(10 ** 30, 1))
except ZeroDivisionError as e:
    print("ZeroDivisionError", e)
try:
    print(math.log(-(10 ** 30), 1))
except (ValueError, ZeroDivisionError) as e:
    print(type(e).__name__, e)
