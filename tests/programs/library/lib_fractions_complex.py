# Fractions with complex numbers: the operators with a complex number on the right, equality and
# the complex value (complex(f) is rejected: see tests/errors/library/lib_fractions_complex.py).
from fractions import Fraction

a = Fraction(3, 4)
print(a + 2j, a * (1 + 1j), a - 1j, a / 2j, a ** 2j, a.__complex__())
print(a == complex(0.75, 0), a == 0.75j, Fraction(0) == 0j, a != 1j)
