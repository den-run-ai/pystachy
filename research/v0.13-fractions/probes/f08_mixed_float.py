from fractions import Fraction

f = Fraction(3, 8)
g = 0.1
print(f + g, g + f, f * g, g / f, f ** 0.5, 0.5 ** f, f == 0.375, f < 0.4)
print(f // 0.1, f % 0.1, divmod(f, 0.125), type(f + g).__name__, type(f + 1).__name__)
print(Fraction(1, 2) == Fraction(1, 2), Fraction(1, 2) is Fraction(1, 2))
