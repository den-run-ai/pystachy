# A reflected method of Fraction takes a Fraction left operand as CPython's numbers.Rational
# branch does (Fraction(a) op b), as well as ints, bools, floats and complex numbers.
from fractions import Fraction

a = Fraction(1, 2)
b = Fraction(1, 3)
print(a.__radd__(b), a.__rsub__(b), a.__rmul__(b), a.__rtruediv__(b))
print(a.__rfloordiv__(b), a.__rmod__(b), a.__rdivmod__(b))
print(b.__rfloordiv__(Fraction(7, 2)), b.__rmod__(Fraction(7, 2)), b.__rdivmod__(Fraction(-7, 2)))
print(a.__radd__(3), a.__rsub__(True), a.__rmul__(4), a.__rtruediv__(1))
print(a.__radd__(0.25), a.__rmul__(2.0), a.__rmod__(1.75))
print(a.__radd__(1j), 3 - a, 2 / b, 7 // b, 7 % b, divmod(7, b))
