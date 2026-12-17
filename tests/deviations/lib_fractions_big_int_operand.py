# pystachy: python-int
# Documented deviation (docs/python-int.md#calls-reads-and-conversions): an int operand of an
# object's arithmetic operator is a 64-bit value, also in a module that opts in to promoting ints,
# so a larger int on either side of a Fraction's operator raises OverflowError where CPython
# computes the result. Fraction(n) converts it first; comparisons take it as it is.
from fractions import Fraction

big = 10**25
print(Fraction(1, 3) + Fraction(big), Fraction(big) * Fraction(1, 3), Fraction(1, 3) < big)
try:
    print(Fraction(1, 3) + big)
except OverflowError as e:
    print("Fraction + int:", e)
try:
    print(big * Fraction(1, 3))
except OverflowError as e:
    print("int * Fraction:", e)
