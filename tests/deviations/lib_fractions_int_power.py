# pystachy: python-int
# Documented deviation (lib/compatibility.md#fractions): an int raised to a Fraction is an
# int | Fraction | float, as its value is an int for a whole non-negative exponent, a Fraction for
# a whole negative one and a float otherwise; the int of such a union is 64-bit (see
# docs/python-int.md#storage-boundaries), so a larger power raises OverflowError where CPython
# returns it.
from fractions import Fraction

print(2 ** Fraction(3), 2 ** Fraction(-3), 2 ** Fraction(1, 2), 3 ** Fraction(30))
try:
    print(2 ** Fraction(100))
except OverflowError as e:
    print("int ** Fraction:", e)
