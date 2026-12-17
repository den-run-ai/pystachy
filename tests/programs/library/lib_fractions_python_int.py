# pystachy: python-int
# Fractions of integers past 64 bits: arithmetic, hashes, conversions and text in a module that
# opts in to promoting ints, as CPython's are exact at any size.
import math
from fractions import Fraction

f = Fraction(10**30, 3)
print(f, f + 1, f * f, f / Fraction(10**20), f // 7, f % 7, divmod(f, Fraction(3, 10**10)), f + Fraction(10**25))
print(Fraction(2**100, 3**50) * Fraction(3**49, 2**99), Fraction(10**40 + 1, 10**20) // 3)
print(Fraction(-10**25, 7) ** 3, Fraction(2, 3) ** 100 < Fraction(1, 10**17), Fraction(3, 2) ** -60)
print(hash(f), hash(Fraction(10**30, 7)), hash(Fraction(-2**70, 3)), hash(Fraction(2**64)) == hash(2**64))
print(hash(Fraction(1, 2**61 - 1)), hash(Fraction(-1, 2**61 - 1)), hash(Fraction(2**61 - 1, 2)))
print(int(f), math.floor(-f), math.ceil(f), round(f), round(f, -25), float(f), float(Fraction(1, 10**400)))
print(float(Fraction(10**400, 3 * 10**399)), Fraction(1e300), Fraction(5e-324), Fraction("1e100"))
print(Fraction("123456789012345678901234567890.123456789"), Fraction("-1e-30"), Fraction(10**20, 10**30))
print(f.numerator, f.denominator, f.as_integer_ratio(), f == 10**30 / 3, f > 10**29, Fraction(10**20) == 10**20)
print(format(Fraction(10**25, 3), ","), format(Fraction(10**25, 7), ".5e"), format(Fraction(10**20, 7), "G"))
print(Fraction(10**30 + 1, 10**30).limit_denominator(10**12), Fraction(math.pi).limit_denominator(10**15))
x = Fraction(1, 3)
for _ in range(5):
    x = x * x + Fraction(1, 7)
print(len(str(x)), x.denominator % 1000, float(x))
