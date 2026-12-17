# error: complex() first argument must be a string or a number, not 'Fraction'
# complex() does not call a class's __complex__() (Fraction has one): Fraction.__complex__() or
# complex(float(f)) gives the value.
from fractions import Fraction

print(complex(Fraction(1, 2)))
