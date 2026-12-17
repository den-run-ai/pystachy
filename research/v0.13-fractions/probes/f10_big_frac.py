from fractions import Fraction

n = 2 ** 40
f = Fraction(n, 3)
g = f * f * f
print(g, g.numerator.bit_length())
h = Fraction(1, 3) ** 50
print(h.denominator.bit_length())
x = Fraction(1)
for i in range(1, 40):
    x *= Fraction(i + 1, i)
print(x)
print(Fraction("123456789012345678901234567890/3"))
print(Fraction(1, 2 ** 62) + Fraction(1, 2 ** 62 - 1))
