# error: __add__() returns both Fraction and float
# An operator of a Fraction and a dynamic Any value is rejected: the method compiled for the Any
# operand would return a Fraction, a float or a complex number. Fraction(v) converts it first.
# pystachy: dynamic-any
from typing import Any
from fractions import Fraction

v: Any = 3
print(Fraction(1, 2) + v)
