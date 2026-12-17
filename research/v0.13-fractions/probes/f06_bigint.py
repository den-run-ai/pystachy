from fractions import Fraction

a = Fraction(10 ** 30, 7)
print(a * Fraction(7, 10 ** 30), a + 1, Fraction(2 ** 70, 3) + Fraction(1, 3))
print(Fraction(1, 3) ** 50)
x = Fraction(1)
for i in range(1, 40):
    x *= Fraction(i + 1, i)
print(x)
print(Fraction("123456789012345678901234567890/3"))
