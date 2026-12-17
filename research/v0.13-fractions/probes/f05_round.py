import math
from fractions import Fraction

for f in [Fraction(5, 2), Fraction(7, 2), Fraction(-5, 2), Fraction(10, 3), Fraction(-10, 3)]:
    print(f, round(f), round(f, 1), math.floor(f), math.ceil(f), math.trunc(f), int(f), float(f), bool(f))
print(round(Fraction(1234, 100), -1), bool(Fraction(0)), float(Fraction(1, 3)))
